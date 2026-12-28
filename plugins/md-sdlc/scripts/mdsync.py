"""
mdsync.py -- the Direct-User side of what the Distributed-Container controller does
(spec Part 1 §1.8, Part 2 §2.6): it binds an execution, records each stage run and
review in the same local version store, and syncs to north with the same events.

    python mdsync.py start [repo-url] <issue> [target-branch]   get/create the execution in north, check out sdlc-<id>
                                                   (repo-url defaults to the origin remote)
    python mdsync.py begin [id] <stage>            before a stage is generated: record its inputs (based_on)
                                                   (--refresh-issue, spec only: fetch the issue again first)
    python mdsync.py hold [id] implementation      instead of `end`: keep its tokens, leave the code uncommitted
                                                   for the user to look over; `end` later commits and saves it
    python mdsync.py end [id] <stage>              after it: record the version, report the run
    python mdsync.py reviewed [id] <stage>         after its review: record the review run and score
    python mdsync.py sync [id] [stage]             send the latest reviewed version(s) to north
    python mdsync.py raise-pr [id]                 push sdlc-<id>, open its pull request, record it in north
    python mdsync.py status [id]                   what north holds
    python mdsync.py restore [id]                  fetch the latest files of every stage from north
    python mdsync.py id [id]                       print the execution id
    python mdsync.py login [--url U] [--start | --wait | --device [--wait]] [--provider P]   sign in to north (mdlogin.py)
    python mdsync.py logout | whoami

Run it from the working repo. On the execution's branch, sdlc-<id>, the execution
id may be left out: it is taken from the branch name. The sync code itself is the container's
(sdlc/, vendored by vendor.py); this file is only the controller's part of it.

`login` (mdlogin.py, a port of node-cli's /login) writes the north session
token to ~/.majordomo/credentials.json ($MAJORDOMO_CREDENTIALS, or $MAJORDOMO_HOME/credentials.json), the same file
the Node CLI uses. MAJORDOMO_TOKEN in the environment overrides it. North's API
base comes from BACKEND_API_URL (environment, then ./.env, then ~/.majordomo/.env,
then the URL the login stored). TENANT_ID and WORKSPACE_ID (environment, then ./.env,
then ~/.majordomo/.env; each key is taken from the first that has it) are sent on
every call as X-Tenant-Id / X-Workspace-Id, each only when set: the platform north
needs both (the repo's policy must belong to them), a local north neither. A session
belongs to the tenant it was signed in with, so changing TENANT_ID needs a new login.

The issue and the pull request go through the repo host's REST API (GitHub or Bitbucket
Cloud, by the repo URL), as the container's issue.py / pullrequest.py do. The token is
REPO_TOKEN (environment, then ./.env, then ~/.majordomo/.env); for GitHub also GH_TOKEN /
GITHUB_TOKEN, else `gh auth token`. Bitbucket takes `username:app_password` (Basic) or an
access token (Bearer). A Jira key is read with JIRA_SITE / JIRA_EMAIL / JIRA_TOKEN.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Mapping, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sdlc import events as ev  # noqa: E402
from sdlc import gitops, syncer  # noqa: E402
from sdlc.config import Config  # noqa: E402
from sdlc.provider import BITBUCKET, GITHUB, bitbucket_auth_header, parse_repo  # noqa: E402
from sdlc.transport import (NotAuthenticated, Outbox, Rejected, RestTransport, ScopeMismatch,  # noqa: E402,F401
                            ScopeRequired, Transport, TransportError, TransportUnavailable)
from sdlc.versions import VersionStore  # noqa: E402

import mdlogin  # noqa: E402
import usage  # noqa: E402
from mdlogin import CMD, SCOPE_HINT, credentials_path, load_credentials, majordomo_home  # noqa: E402,F401

MODE = "direct-user"
AGENT = usage.agent(os.environ)                 # "codex" or "claude-code"
LOGIN_HINT = f"run {CMD}login (or set MAJORDOMO_TOKEN)"
# A 401 on a token that was fine before: north binds a session to the tenant it was made for.
RELOGIN_HINT = f"{LOGIN_HINT}; a login is valid only for the TENANT_ID it was made with"
# The platform north's answers when TENANT_ID / WORKSPACE_ID are set but don't fit the repo
# (sdlc.transport.ScopeMismatch); scope_required is mdlogin.SCOPE_HINT.
MISMATCH_HINTS = {
    "workspace_mismatch": "the repo is registered in another workspace -- set WORKSPACE_ID to that workspace",
    "unknown_tenant": "Majordomo does not know this TENANT_ID -- set it to the repo's tenant",
    "repo_not_registered": ("the repo is not registered in this tenant and workspace -- check TENANT_ID and "
                            "WORKSPACE_ID, and that the repo URL is exactly the one registered in Majordomo"),
}
_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

# The container's stage -> artifact mapping (adapter/claude_code.py STAGE_SKILLS).
ARTIFACTS = {"spec": "spec.md", "plan": "plan.md", "ut-cases": "unit-test-cases.md",
             "implementation": "implementation-summary.md", "unit-test": "test-report.md"}
REVIEW_FILE, RUBRIC_FILE = "review.md", "rubric.json"
STAGE_ALIASES = {**{s: s for s in ev.STAGES}, "implement": "implementation", "ut": "ut-cases",
                 "unittest": "unit-test", "unit-tests": "unit-test"}
SETUP_REPORT_PATH = f"{ev.SETUP_DIR}/setup-report.md"
TARGET_SHA_STAGES = ("spec", "plan", "ut-cases", "implementation", "unit-test")   # every stage (north TargetSHAStages)
MAX_PR_SUMMARY_CHARS = 3000                       # pullrequest.MAX_SUMMARY_CHARS
EXECUTION_FILE, ISSUE_FILE, PENDING_DIR = "execution.json", "issue.json", ".pending"

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SCP_RE = re.compile(r"^(?:[^@/\s]+@)?([^:/\s]+):(?!//)(.+)$")      # git@host:owner/repo

def looks_like_repo_url(arg: str) -> bool:
    """A repo URL (https://..., ssh://..., git@host:path), never an issue id or branch."""
    arg = (arg or "").strip()
    return "://" in arg or bool(re.match(r"^[^@/\s]+@[^:/\s]+:", arg))

def normalize_repo_url(url: str) -> str:
    """The repo URL as Majordomo registers it: https://host/owner/repo, with no
    credentials, no trailing slash and no .git suffix. SSH remotes become https."""
    url = (url or "").strip()
    m = _SCP_RE.match(url) if "://" not in url else None
    if m:
        url = f"https://{m.group(1)}/{m.group(2)}"
    scheme, sep, rest = url.partition("://")
    if sep:
        host, slash, path = rest.partition("/")
        host = host.rsplit("@", 1)[-1]                  # drop user:token@ from the remote
        if scheme in ("ssh", "git", "git+ssh", "http"):
            scheme = "https"
            host = host.split(":", 1)[0]                # an ssh port is not the web one
        url = f"{scheme}://{host}{slash}{path}"
    url = url.rstrip("/")
    if url.lower().endswith(".git"):
        url = url[:-4].rstrip("/")
    return url

def origin_url(root: str) -> str:
    rc, out, _ = gitops._git(root, "remote", "get-url", "origin")
    if rc != 0 or not out:
        raise MdsyncError("this repo has no origin remote -- give the repo URL: "
                          f"{CMD}start <repo-url> <issue-id> [target-branch].")
    return out.strip()

def split_start_args(items: List[str], root: str) -> Tuple[str, str, str]:
    """[repo-url] <issue> [target-branch] -> (repo_url, issue, target_branch)."""
    items = list(items)
    repo_url = items.pop(0) if items and looks_like_repo_url(items[0]) else origin_url(root)
    if not items or len(items) > 2:
        raise MdsyncError("usage: mdsync start [repo-url] <issue> [target-branch]")
    return normalize_repo_url(repo_url), items[0], items[1] if len(items) > 1 else ""


class MdsyncError(Exception):
    """A problem to show the user as-is; exit status 1."""


# "north" is the backend's internal name; users see Majordomo. The word alone is rewritten,
# never part of an identifier, path, URL or host (north_version, http://north-svc:8000/...).
_NORTH_RE = re.compile(r"(?<![\w./:@-])[Nn]orth(?![\w/@-]|[.:][\w/])")


def brand(text: str) -> str:
    """User-facing text with the backend called Majordomo, including what the vendored sdlc/
    modules (kept byte for byte with the container's) say through `say`."""
    return _NORTH_RE.sub("Majordomo", text)


def say(text: str = "") -> None:
    print(brand(str(text)), flush=True)


# ---- login, credentials, north endpoint (node-cli's creds.js / config.js) ----
def is_expired(expires_at: object, now: Optional[datetime] = None) -> bool:
    """A missing or unreadable expiry never expires, as in node-cli."""
    if not isinstance(expires_at, str) or not expires_at:
        return False
    try:
        t = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    except ValueError:
        return False
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t <= (now or datetime.now(timezone.utc))


def resolve_token(env: Mapping[str, str], creds: Optional[dict]) -> str:
    """The bearer for north: MAJORDOMO_TOKEN, else the stored login. "" when there is
    no login at all (a north without authentication needs none; one that needs it says 401)."""
    override = (env.get("MAJORDOMO_TOKEN") or "").strip()
    if override:
        return override
    if not creds:
        return ""
    if is_expired(creds.get("expires_at")):
        raise MdsyncError(f"your Majordomo login has expired -- {LOGIN_HINT}.")
    return str(creds["token"])


def read_env_file(path: str) -> Dict[str, str]:
    """KEY=value lines; blank lines, # comments and an `export ` prefix are skipped, matching quotes stripped."""
    out: Dict[str, str] = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return out
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[key.strip()] = value
    return out


def _env_file(env: Mapping[str, str], root: str) -> Dict[str, str]:
    """The .env settings: MAJORDOMO_ENV_FILE, else <root>/.env, with the gaps filled from
    ~/.majordomo/.env (MAJORDOMO_HOME overrides the folder), as the node CLI does."""
    local = read_env_file(env.get("MAJORDOMO_ENV_FILE") or os.path.join(root, ".env"))
    return {**read_env_file(os.path.join(majordomo_home(env), ".env")), **local}


def api_base(env: Mapping[str, str], root: str, creds: Optional[dict]) -> str:
    url = (env.get("BACKEND_API_URL") or _env_file(env, root).get("BACKEND_API_URL")
           or (creds or {}).get("api_url") or "").strip().rstrip("/")
    if not url:
        raise MdsyncError("No Majordomo API configured -- set BACKEND_API_URL in your environment, ./.env or "
                          "~/.majordomo/.env (e.g. BACKEND_API_URL=http://127.0.0.1:8000/sdlc/v1), "
                          "or log in with it set.")
    if url.endswith("/status"):
        raise MdsyncError(f"BACKEND_API_URL ends with /status ({url}) -- point it at the API base instead: "
                          f"{url[:-len('/status')]}/sdlc/v1")
    # A URL written for containers; this runs on the host.
    return url.replace("host.docker.internal", "127.0.0.1")


def scope(env: Mapping[str, str], root: str) -> Tuple[str, str]:
    """(TENANT_ID, WORKSPACE_ID): the environment, then the .env file; "" when unset."""
    file = _env_file(env, root)

    def get(key: str) -> str:
        return (env.get(key) or file.get(key) or "").strip()
    return get("TENANT_ID"), get("WORKSPACE_ID")


def scope_headers(env: Mapping[str, str], root: str) -> Dict[str, str]:
    """The X-Tenant-Id / X-Workspace-Id headers of scope(), each only when set (for mdlogin)."""
    tenant, workspace = scope(env, root)
    return {k: v for k, v in (("X-Tenant-Id", tenant), ("X-Workspace-Id", workspace)) if v}


def check_scope(env: Mapping[str, str], root: str) -> None:
    """Refuse TENANT_ID / WORKSPACE_ID that north would refuse anyway: one without the other,
    or a value that is not a UUID. Neither set is left to north (a local north needs none)."""
    tenant, workspace = scope(env, root)
    if bool(tenant) != bool(workspace):
        raise MdsyncError(f"only {'TENANT_ID' if tenant else 'WORKSPACE_ID'} is set -- {SCOPE_HINT}.")
    for name, value in (("TENANT_ID", tenant), ("WORKSPACE_ID", workspace)):
        if value and not _UUID_RE.match(value):
            raise MdsyncError(f"{name} {value!r} is not a UUID -- {SCOPE_HINT}.")


def scope_hint(code: str) -> str:
    """What to fix for a scope refusal: scope_required, or a ScopeMismatch code."""
    return MISMATCH_HINTS.get(code, SCOPE_HINT)


def north(env: Mapping[str, str], root: str) -> RestTransport:
    creds = load_credentials(env)
    tenant, workspace = scope(env, root)
    return RestTransport(api_base(env, root, creds), resolve_token(env, creds),
                         tenant_id=tenant, workspace_id=workspace)


# ---- the working repo and the execution ------------------------------------------
def repo_root(cwd: Optional[str] = None) -> str:
    cwd = cwd or os.getcwd()
    rc, out, _ = gitops._git(cwd, "rev-parse", "--show-toplevel")
    if rc != 0 or not out:
        raise MdsyncError("not inside a git repository -- run this from the working repo.")
    return os.path.normpath(out)


def execution_dir(root: str, execution_id: str) -> str:
    if not _ID_RE.match(execution_id or ""):
        raise MdsyncError(f"{execution_id!r} is not an execution id.")
    return os.path.join(root, ".majordomo", "execution", execution_id)


def resolve_stage(arg: str) -> str:
    stage = STAGE_ALIASES.get((arg or "").strip().lower())
    if not stage:
        raise MdsyncError(f"unknown stage {arg!r}; stages: {', '.join(ev.STAGES)}.")
    return stage


def is_stage(arg: Optional[str]) -> bool:
    return (arg or "").strip().lower() in STAGE_ALIASES


def branch_execution_id(root: str) -> Optional[str]:
    """The execution id in the current branch's name, sdlc-<id>, or None."""
    m = re.match(r"^sdlc-(.+)$", gitops.current_branch(root) or "")
    return m.group(1) if m and _ID_RE.match(m.group(1)) else None


def resolve_execution_id(root: str, given: Optional[str]) -> str:
    """The id given, else the one in the branch name: on sdlc-<id> the id may be left out."""
    if given:
        return given
    eid = branch_execution_id(root)
    if not eid:
        cur = gitops.current_branch(root) or "a detached HEAD"
        raise MdsyncError(f"no execution id given, and you are on {cur}, not an sdlc-<execution-id> branch -- "
                          "pass the execution id, or switch to the execution's branch.")
    return eid


def split_id_and_stage(cmd: str, items: List[str]) -> Tuple[Optional[str], Optional[str]]:
    """([execution-id], stage) of a command line. An argument that names a stage is the
    stage; any other is the execution id, which may be left out on its sdlc-<id> branch."""
    stage_required = cmd in ("begin", "hold", "end", "reviewed")
    takes_stage = stage_required or cmd == "sync"
    usage = f"usage: mdsync {cmd} [execution-id]" + (" <stage>" if stage_required else " [stage]" if takes_stage else "")
    if len(items) > (2 if takes_stage else 1):
        raise MdsyncError(usage)
    eid = stage = None
    for item in items:
        if takes_stage and is_stage(item) and stage is None:
            stage = resolve_stage(item)
        elif eid is None:
            eid = item
        else:
            raise MdsyncError(usage)
    if stage_required and stage is None:
        raise MdsyncError(usage if not items else f"unknown stage {items[-1]!r}; stages: {', '.join(ev.STAGES)}.")
    return eid, stage


def _read_json(path: str) -> Optional[dict]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


class Execution:
    """One bound execution in the working repo: its metadata, version store and north."""

    def __init__(self, root: str, execution_id: str, transport: Optional[Transport] = None,
                 env: Mapping[str, str] = os.environ):
        self.root = root
        self.dir = execution_dir(root, execution_id)
        self.meta = _read_json(os.path.join(self.dir, EXECUTION_FILE))
        if not self.meta or self.meta.get("execution_id") != execution_id:
            raise MdsyncError(f"execution {execution_id} is not set up in this repo -- "
                              f"run {CMD}start <issue> first.")
        self.cfg = Config(execution_id=execution_id, mode=MODE, repo_url=normalize_repo_url(self.meta["repo_url"]),
                          target_branch=self.meta["target_branch"], agent_name=AGENT, transport="rest",
                          agent_cwd=root)
        self.store = VersionStore(self.dir)
        self._transport = transport
        self._env = env

    @property
    def transport(self) -> Transport:
        if self._transport is None:
            self._transport = north(self._env, self.root)
        return self._transport

    @property
    def branch(self) -> str:
        return self.meta.get("branch") or self.cfg.branch

    @property
    def issue_ref(self) -> str:
        return self.meta.get("issue_ref", "")

    def check_branch(self) -> None:
        cur = gitops.current_branch(self.root)
        if cur != self.branch:
            say(f"warning: you are on {cur or 'a detached HEAD'}, not {self.branch} -- this execution's branch.")
        # A branch made by an older /start tracks the target branch; repair it on its next command.
        note = gitops.own_upstream(self.root, self.branch)
        if note:
            say(note)

    def report_run(self, run: dict) -> str:
        try:
            transport = self.transport
        except MdsyncError as e:                        # no usable login or URL: keep the run for the next sync
            Outbox(self.cfg.outbox_dir).append(ev.stage_run_event(self.cfg.execution_id, run, mode=MODE))
            return f"its run record is queued for the next sync ({e})"
        res = syncer.report_run(transport, self.cfg, run)
        if res["reported"]:
            return "its run is recorded in Majordomo (files unsynced)"
        if res["queued"]:
            return ("Majordomo is unreachable (or needs TENANT_ID and WORKSPACE_ID that match the repo), so its run "
                    "record is queued (files unsynced)")
        hint = f" -- {RELOGIN_HINT}" if res.get("reason") == "not_authenticated" else ""
        return f"warning: Majordomo did not record the run ({res.get('reason')}): {res.get('message', '')}{hint}"


# ---- start -------------------------------------------------------------------------
def _checkout(root: str, branch: str, target_branch: str) -> str:
    """Put the repo on `branch`: as it is, the local branch, the remote one, or a new
    one from origin/<target_branch>. Never resets or forces anything.

    The branch only ever tracks origin/<branch>, never origin/<target_branch>: tracking the target
    would make an editor's Push / Sync Changes send the execution's commits to the target branch."""
    if gitops.current_branch(root) == branch:
        how = f"already on {branch}"
    else:
        gitops._git(root, "fetch", "-q", "origin", timeout=180)
        if gitops._branch_tip(root, branch):
            args, how = ["checkout", "-q", branch], f"checked out {branch}"
        elif gitops.remote_tip(root, branch):
            gitops._git(root, "fetch", "-q", "origin", f"{branch}:refs/remotes/origin/{branch}", timeout=180)
            args, how = ["checkout", "-q", "-b", branch, "--track", f"origin/{branch}"], f"checked out {branch} from origin"
        else:
            # --no-track: the new branch has no upstream until /sync implementation or /raise-pr
            # pushes it to origin/<branch>, which then becomes its upstream.
            args = ["checkout", "-q", "--no-track", "-b", branch, f"origin/{target_branch}"]
            how = f"created {branch} from origin/{target_branch}"
        rc, _, err = gitops._git(root, *args)
        if rc != 0:
            raise MdsyncError(f"couldn't switch to {branch}: {err}")
    note = gitops.own_upstream(root, branch)            # an existing branch from an older /start
    return f"{how}\n{note}" if note else how


# ---- the repo host: issue and pull request over REST (issue.py / pullrequest.py) --------
GITHUB_API, BITBUCKET_API = "https://api.github.com", "https://api.bitbucket.org/2.0"
HOST_NAMES = {GITHUB: "GitHub", BITBUCKET: "Bitbucket"}
TOKEN_HINTS = {
    GITHUB: "no GitHub token -- run `gh auth login`, or set REPO_TOKEN (or GH_TOKEN) to a token with "
            "pull-request write access",
    BITBUCKET: "no Bitbucket token -- set REPO_TOKEN (environment, ./.env or ~/.majordomo/.env) to "
               "username:app_password, or to a repository or workspace access token with Pull requests: write",
}


class HttpError(Exception):
    """A repo host or Jira call that failed. `status` is 0 when the host could not be reached."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def repo_setting(env: Mapping[str, str], root: str, key: str) -> str:
    """KEY from the environment, else ./.env, else ~/.majordomo/.env (as BACKEND_API_URL); "" when unset."""
    return (env.get(key) or _env_file(env, root).get(key) or "").strip()


def repo_token(provider: str, env: Mapping[str, str], root: str, run=subprocess.run) -> str:
    """REPO_TOKEN; for GitHub also GH_TOKEN / GITHUB_TOKEN, else the user's `gh` login. "" when none."""
    keys = ("REPO_TOKEN", "GH_TOKEN", "GITHUB_TOKEN") if provider == GITHUB else ("REPO_TOKEN",)
    for key in keys:
        token = repo_setting(env, root, key)
        if token:
            return token
    if provider != GITHUB:
        return ""
    try:
        r = run(["gh", "auth", "token"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return (r.stdout or "").strip() if r.returncode == 0 else ""


def _error_message(exc: urllib.error.HTTPError) -> str:
    """The reason in an error body: GitHub's {message, errors}, Bitbucket's {error: {message}},
    Jira's {errorMessages}."""
    try:
        data = json.loads(exc.read().decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return str(exc.reason or "")
    if not isinstance(data, dict):
        return str(exc.reason or "")
    if isinstance(data.get("error"), dict):
        return str(data["error"].get("message") or exc.reason or "")
    parts = [str(data.get("message") or "")]
    if isinstance(data.get("errors"), list):
        parts += [str(e.get("message") or e.get("code") or "") for e in data["errors"] if isinstance(e, dict)]
    parts += [str(m) for m in data.get("errorMessages") or []]
    return "; ".join(p for p in parts if p) or str(exc.reason or "")


def _http_json(method: str, url: str, auth: Optional[str], body: Optional[dict] = None,
               accept: str = "application/json", timeout: int = 20):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", accept)
    req.add_header("User-Agent", "majordomo-cli")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if auth:
        req.add_header("Authorization", auth)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as exc:
        raise HttpError(exc.code, _error_message(exc)) from None
    except (urllib.error.URLError, OSError, ValueError) as exc:
        from sdlc.transport import sandbox_network_hint  # same scripts folder
        raise HttpError(0, f"{getattr(exc, 'reason', exc)}{sandbox_network_hint(url)}") from None


def _host(http, provider: str, method: str, url: str, token: str, body: Optional[dict] = None):
    """A GitHub or Bitbucket API call: that host's Accept header and token scheme."""
    if provider == BITBUCKET:
        return http(method, url, bitbucket_auth_header(token), body, "application/json")
    return http(method, url, f"token {token}" if token else None, body, "application/vnd.github+json")


def _hint(exc: HttpError, host: str, need: str = "pull-request write access") -> str:
    if exc.status in (401, 403):
        return f"{host} refused the token (it needs {need}): {exc}"
    if exc.status == 404:
        return f"{host} could not find the repository, issue or branch for this token: {exc}"
    if exc.status == 0:
        return f"could not reach {host}: {exc}"
    return f"{host} answered {exc.status}: {exc}"


def _href(obj) -> str:
    """A Bitbucket object's links.html.href."""
    links = obj.get("links") if isinstance(obj, dict) else None
    return str(((links or {}).get("html") or {}).get("href") or "")


def jira_site(raw: str) -> str:
    """JIRA_SITE as a bare host: accepts yourteam.atlassian.net or https://yourteam.atlassian.net/."""
    return re.sub(r"^https?://", "", (raw or "").strip()).strip("/")


def adf_to_text(node) -> str:
    """Plain text from a Jira Atlassian Document Format value (or a plain string, which API v2 returns)."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    kind, kids = node.get("type"), node.get("content") or []
    if kind == "text":
        return node.get("text", "")
    if kind == "hardBreak":
        return "\n"
    if kind == "rule":
        return "---"
    if kind in ("mention", "emoji", "inlineCard"):
        attrs = node.get("attrs") or {}
        return str(attrs.get("text") or attrs.get("shortName") or attrs.get("url") or "")
    if kind in ("bulletList", "orderedList"):
        lines = []
        for i, item in enumerate(kids, 1):
            body = adf_to_text(item).strip("\n")
            lines.append(f"{i}. {body}" if kind == "orderedList" else f"- {body}")
        return "\n".join(lines)
    inner = "".join(adf_to_text(k) for k in kids) if kind in ("paragraph", "heading", "tableCell", "tableHeader") \
        else "\n".join(t for t in (adf_to_text(k) for k in kids) if t != "")
    if kind == "codeBlock":
        return "```\n" + inner + "\n```"
    return inner


class IssueFetchError(Exception):
    """The issue's parent could not be fetched or read: a message that says what to fix."""


TIMELINE_PAGE_SIZE, TIMELINE_MAX_PAGES = 100, 50


def _jira_mapped(host: str, data: dict, key: str) -> dict:
    fields = data.get("fields") or {}
    return {"title": fields.get("summary") or "", "body": adf_to_text(fields.get("description")).strip(),
            "url": f"https://{host}/browse/{data.get('key') or key}"}


def _fetch_jira_issue(site: str, email: str, token: str, key: str, http) -> dict:
    """The issue in issue.json's format, with "parent" (its parent issue: a sub-task's parent, a
    story's epic) when it has one. A parent that can't be fetched raises IssueFetchError."""
    host = jira_site(site)
    auth = "Basic " + base64.b64encode(f"{email}:{token}".encode("utf-8")).decode("ascii")

    def get(k: str, fields: str):
        data = http("GET", f"https://{host}/rest/api/3/issue/{urllib.parse.quote(k)}?fields={fields}",
                    auth, None, "application/json")
        return data if isinstance(data, dict) else {}
    data = get(key, "summary,description,parent")
    issue = _jira_mapped(host, data, key)
    parent = (data.get("fields") or {}).get("parent")
    parent_key = parent.get("key") if isinstance(parent, dict) else ""
    if parent_key:
        try:
            pdata = get(parent_key, "summary,description")
        except HttpError as e:
            if e.status in (401, 403, 404):
                raise IssueFetchError(f"{key} has a parent issue, {parent_key}, that this Jira account can't read "
                                      f"(HTTP {e.status}); give it browse access to {parent_key}, then run "
                                      "again") from None
            raise IssueFetchError(f"couldn't fetch {parent_key}, the parent issue of {key}, from Jira ({e})") from None
        issue["parent"] = dict(_jira_mapped(host, pdata, parent_key), ref=str(pdata.get("key") or parent_key))
    return issue


def _github_repo_of(api_url: str) -> Optional[Tuple[str, str]]:
    """(owner, repo) of a GitHub API URL: https://api.github.com/repos/<owner>/<repo>[/...]."""
    m = re.match(r"^https://api\.github\.com/repos/([^/]+)/([^/]+)", api_url or "")
    return (m.group(1), m.group(2)) if m else None


def _github_has_hidden_parent(owner: str, repo: str, number: str, token: str, http) -> bool:
    """Whether the issue's timeline says it has a parent although the issue showed none. GitHub
    leaves parent_issue_url out when the token can't read the parent's repository, but its
    timeline still lists the parent_issue_added event. The latest parent event decides."""
    latest = ""
    for page in range(1, TIMELINE_MAX_PAGES + 1):
        events = _host(http, GITHUB, "GET", f"{GITHUB_API}/repos/{owner}/{repo}/issues/{number}/timeline"
                       f"?per_page={TIMELINE_PAGE_SIZE}&page={page}", token)
        if not isinstance(events, list):
            break
        for e in events:
            name = e.get("event") if isinstance(e, dict) else None
            if isinstance(name, str) and name.startswith("parent_issue"):
                latest = name
        if len(events) < TIMELINE_PAGE_SIZE:
            break
    return latest == "parent_issue_added"


def _github_parent(owner: str, repo: str, number: str, token: str, data: dict, http) -> Optional[dict]:
    """The issue's parent in issue.json's format, or None when it has none. Its ref is the number,
    or owner/repo#number when it is in another repository. Raises IssueFetchError when it has a
    parent that can't be fetched or read (the container's issue.py does the same)."""
    parent_url = data.get("parent_issue_url") or ""
    if not parent_url:
        try:
            hidden = _github_has_hidden_parent(owner, repo, number, token, http)
        except HttpError as e:
            raise IssueFetchError(f"couldn't check issue {number} for a parent issue ({_hint(e, 'GitHub', READ_ISSUES)})") from None
        if hidden:
            raise IssueFetchError(f"issue {number} has a parent issue that this token can't read; give the token "
                                  "read access to the parent issue's repository, then run again")
        return None
    where = _github_repo_of(parent_url)
    repo_name = f"{where[0]}/{where[1]}" if where else "the parent issue's repository"
    try:
        parent = _host(http, GITHUB, "GET", parent_url, token)
    except HttpError as e:
        if e.status in (401, 403, 404):
            raise IssueFetchError(f"issue {number} has a parent issue that this token can't read (HTTP {e.status}); "
                                  f"give the token read access to {repo_name}, then run again") from None
        raise IssueFetchError(f"couldn't fetch the parent issue of {number} ({_hint(e, 'GitHub', READ_ISSUES)})") from None
    parent = parent if isinstance(parent, dict) else {}
    pnum = str(parent.get("number") or "").strip() or parent_url.rstrip("/").rsplit("/", 1)[-1]
    pwhere = _github_repo_of(parent.get("repository_url") or "") or where
    same = not pwhere or (pwhere[0].lower(), pwhere[1].lower()) == (owner.lower(), repo.lower())
    return {"ref": pnum if same else f"{pwhere[0]}/{pwhere[1]}#{pnum}", "title": parent.get("title") or "",
            "body": parent.get("body") or "", "url": parent.get("html_url") or ""}


READ_ISSUES = "read access to the repository's issues"


def _fetch_host_issue(provider: str, owner: str, repo: str, number: str, token: str, http) -> dict:
    """The issue in issue.json's format; a GitHub sub-issue also gets "parent" (its parent issue)."""
    if provider == BITBUCKET:
        data = _host(http, provider, "GET", f"{BITBUCKET_API}/repositories/{owner}/{repo}/issues/{number}", token)
        data = data if isinstance(data, dict) else {}
        return {"title": data.get("title") or "", "body": (data.get("content") or {}).get("raw") or "",
                "url": _href(data)}
    data = _host(http, provider, "GET", f"{GITHUB_API}/repos/{owner}/{repo}/issues/{number}", token)
    data = data if isinstance(data, dict) else {}
    issue = {"title": data.get("title") or "", "body": data.get("body") or "", "url": data.get("html_url") or ""}
    parent = _github_parent(owner, repo, number, token, data, http)
    if parent:
        issue["parent"] = parent
    return issue


def try_fetch_issue(repo_url: str, issue_ref: str, root: str = ".", env: Mapping[str, str] = os.environ,
                    http=None, run=subprocess.run) -> Tuple[dict, Optional[str], str]:
    """(issue, why_not, source): the issue in issue.py's cache format {ref, title, body, url}, plus
    "parent" for a sub-issue, and why it could not be fetched (None when it was) and where from
    ("GitHub", "Jira", ...). An issue number is read from the repo's GitHub or Bitbucket tracker, a
    Jira key from Jira (JIRA_SITE / JIRA_EMAIL / JIRA_TOKEN). The issue and its parent are one
    fetch: if the parent fails, so does the fetch. Says nothing and never raises;
    cannot_fetch(why_not, source) tells "nothing can fetch it" from "the fetch failed"."""
    issue = {"ref": issue_ref, "title": "", "body": "", "url": ""}
    http = http or _http_json
    if not issue_ref.isdigit():                                   # a Jira key
        jira = tuple(repo_setting(env, root, k) for k in ("JIRA_SITE", "JIRA_EMAIL", "JIRA_TOKEN"))
        if not all(jira):
            return issue, "JIRA_SITE / JIRA_EMAIL / JIRA_TOKEN are not all set", "Jira"
        label, need = "Jira", "browse access to the issue"
        call = lambda: _fetch_jira_issue(*jira, issue_ref, http)  # noqa: E731
    else:
        repo = parse_repo(repo_url)
        if not repo:
            return issue, f"issues can't be fetched for {repo_url} (only GitHub, Bitbucket and Jira)", ""
        provider, owner, name = repo
        label, need = HOST_NAMES[provider], "read access to the repository's issues"
        call = lambda: _fetch_host_issue(provider, owner, name, issue_ref,  # noqa: E731
                                         repo_token(provider, env, root, run), http)
    try:
        issue.update(call())
    except IssueFetchError as e:                                  # its parent: the message says what to fix
        return issue, str(e), label
    except HttpError as e:
        return issue, f"couldn't fetch issue {issue_ref} ({_hint(e, label, need)})", label
    except Exception as e:                                        # reported, never raised
        return issue, f"couldn't fetch issue {issue_ref} from {label} ({e})", label
    return issue, None, label


def cannot_fetch(why_not: Optional[str], label: str) -> bool:
    """True when nothing can fetch the issue (a Jira key without the Jira settings, a host other
    than GitHub or Bitbucket): the stages run from the reference, as they always have. Any other
    why_not is a fetch that failed, which stops the command."""
    return bool(why_not) and (not label or (label == "Jira" and why_not.startswith("JIRA_SITE")))


def fetch_issue(repo_url: str, issue_ref: str, root: str = ".", env: Mapping[str, str] = os.environ,
                http=None, run=subprocess.run) -> dict:
    """{ref, title, body, url} -- issue.py's cache format -- plus "parent" for a sub-issue. An issue
    number is read from the repo's GitHub or Bitbucket tracker, a Jira key from Jira (JIRA_SITE /
    JIRA_EMAIL / JIRA_TOKEN). Without those settings, or on another host, the ref is kept alone. A
    fetch that fails (the issue or its parent) raises MdsyncError: the command stops."""
    issue, why_not, label = try_fetch_issue(repo_url, issue_ref, root, env, http, run)
    if why_not and not cannot_fetch(why_not, label):
        raise MdsyncError(f"{why_not}. Nothing was written to issue.json; fix that and run {CMD}start again.")
    if why_not and label == "Jira":
        say(f"note: {why_not}; continuing with {issue_ref} as a reference only.")
    if issue.get("parent"):
        say(f"{issue_ref} is a sub-issue of {issue['parent'].get('ref')}: fetched both.")
    return issue


# ---- spec and plan: the latest issue (the container's StageShell._ctx / _keep_issue / _rollback_issue) ----
ISSUE_KEYS = ("title", "body", "url")
# The stages that fetch the issue again before they are generated (`begin <stage> --refresh-issue`):
# only the spec (/md-sdlc:spec, and its generation skills when the user runs one directly). The
# later stages use the issue the saved spec was built from.
REFRESH_STAGES = ("spec",)


def _issue_backup_path(exe: "Execution", stage: str = "spec") -> str:
    """While a run of `stage` that refreshed the issue has not run `end <stage>`: the issue.json it
    replaced, i.e. the issue the saved versions (if any) were built from."""
    return os.path.join(exe.dir, PENDING_DIR, f"{stage}.issue.json")


def refresh_issue(exe: "Execution", fetcher=None, stage: str = "spec") -> None:
    """`begin <stage> --refresh-issue`: fetch the issue again and write it to issue.json straight
    away, so the agent (which reads that file) and the prompt agree. The issue.json it replaces is
    kept aside until `end <stage>` saves a version from the new one; any other command that finds it
    put back first (settle_issue). A sub-issue's parent issue is fetched with it. A fetch that
    fails (the issue or its parent) raises MdsyncError and leaves issue.json as it is: the stage
    does not run. Where nothing can fetch the issue (cannot_fetch), the copy in issue.json is used."""
    path = os.path.join(exe.dir, ISSUE_FILE)
    cached = _read_json(path)
    cached = cached if isinstance(cached, dict) and cached.get("ref") == exe.issue_ref else None
    backup = _issue_backup_path(exe, stage)
    new_backup = _read_json(backup) is None
    if new_backup:                                  # a backup from an unfinished run is the one to keep
        _write_json(backup, {"issue": cached})
    ref = exe.issue_ref
    fetcher = fetcher or (lambda url, r: try_fetch_issue(url, r, exe.root))
    issue, why_not, label = fetcher(exe.meta["repo_url"], ref)
    if why_not and not cannot_fetch(why_not, label):
        if new_backup:                              # nothing was replaced: nothing to put back later
            keep_issue(exe, stage)
        raise MdsyncError(f"{why_not}. issue.json is unchanged and the {stage} stage did not run; fix that and "
                          f"run {CMD}{stage} again.")
    if why_not:
        if cached and any(cached.get(k) for k in ISSUE_KEYS):
            when = f" (fetched {cached['fetched_at']})" if cached.get("fetched_at") else ""
            say(f"warning: {why_not}; continuing with the copy of {ref} fetched earlier{when}.")
        else:
            say(f"warning: {why_not}; continuing with {ref} as a reference only.")
            if cached is None:
                _write_json(path, issue)
        return
    issue["fetched_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    changed = cached is not None and any((cached.get(k) or "") != (issue.get(k) or "") for k in ISSUE_KEYS)
    say(f"fetched the latest {ref} from {label}" + ("; it has changed since it was last fetched." if changed else "."))
    if cached is not None:
        for line in parent_changes(cached, issue):
            say(line)
    elif issue.get("parent"):
        say(f"{ref} is a sub-issue of {issue['parent'].get('ref')}: fetched both.")
    _write_json(path, issue)


def parent_changes(old: dict, new: dict) -> List[str]:
    """What changed about the issue's parent between two fetches (the container's describe_changes)."""
    op = old.get("parent") if isinstance(old.get("parent"), dict) else None
    np = new.get("parent") if isinstance(new.get("parent"), dict) else None
    ref = new.get("ref") or old.get("ref")
    if op is None and np is None:
        return []
    if op is None:
        return [f"{ref} is now a sub-issue of {np.get('ref')}."]
    if np is None:
        return [f"{ref} is no longer a sub-issue of {op.get('ref')}."]
    if op.get("ref") != np.get("ref"):
        return [f"{ref}'s parent issue is now {np.get('ref')} (was {op.get('ref')})."]
    if any((op.get(k) or "") != (np.get(k) or "") for k in ISSUE_KEYS):
        return [f"parent issue {np.get('ref')} has changed since it was last fetched."]
    return []


def keep_issue(exe: "Execution", stage: str = "spec") -> None:
    """`end <stage>` saved a version from issue.json as it is: it stays, and nothing is put back."""
    try:
        os.remove(_issue_backup_path(exe, stage))
    except OSError:
        pass


def settle_issue(exe: "Execution", keep_stage: str = "") -> None:
    """A run that refreshed the issue never ran `end <stage>` (it failed, asked a question that
    was never answered, or was abandoned): put back the issue.json it replaced, so the later
    stages keep the issue the saved versions were built from. `keep_stage`'s own backup is left
    alone: a new refresh of that stage keeps it aside again (refresh_issue)."""
    for stage in REFRESH_STAGES:
        backup = _issue_backup_path(exe, stage)
        if stage == keep_stage or not os.path.exists(backup):
            continue
        data = _read_json(backup)
        previous = data.get("issue") if isinstance(data, dict) else None
        if isinstance(previous, dict):
            _write_json(os.path.join(exe.dir, ISSUE_FILE), previous)
            say(f"note: the last {stage} run did not finish (no `end {stage}`), so issue.json is back to the "
                f"issue the saved versions were built from. Run {CMD}{stage} again to use the latest issue.")
        keep_issue(exe, stage)


def cmd_start(repo_url: str, issue: str, root: str, transport: Transport, issue_fetcher=None,
              target_branch: str = "") -> str:
    repo_url = normalize_repo_url(repo_url)
    body = {"repo_url": repo_url, "issue_ref": issue, "mode": MODE}
    if target_branch:
        body["target_branch"] = target_branch           # north applies it only when it creates the execution
    try:
        _, ex = transport._request("POST", "/executions", body)
    except NotAuthenticated as e:
        raise MdsyncError(f"Majordomo rejected the request (401: {e}) -- {RELOGIN_HINT}.")
    except ScopeRequired as e:
        raise MdsyncError(f"Majordomo refused to create the execution ({e.code}): {scope_hint(e.code)}.")
    except TransportUnavailable as e:
        raise MdsyncError(str(e))
    except Rejected as e:
        raise MdsyncError(f"Majordomo refused to create the execution ({e.code}): {e}")
    eid = str(ex.get("execution_id") or "")
    edir = execution_dir(root, eid)
    meta = {"execution_id": eid, "repo_url": repo_url, "issue_ref": str(ex.get("issue_ref") or issue),
            "branch": ex.get("branch") or f"sdlc-{eid}", "target_branch": ex.get("target_branch") or "main"}
    say(f"execution {eid} ({'created' if ex.get('created') else 'existing'}) for {meta['issue_ref']}, "
        f"target branch {meta['target_branch']}")
    if ex.get("mode") and ex["mode"] != MODE:
        say(f"warning: this execution was started in {ex['mode']} mode; Majordomo keeps one execution per repo "
            "and issue, so these Direct-User stages are recorded on it too.")
    if target_branch and meta["target_branch"] != target_branch:
        say(f"warning: the execution targets {meta['target_branch']}, not {target_branch} "
            "(the target branch is fixed when the execution is created).")
    say(_checkout(root, meta["branch"], meta["target_branch"]))
    _write_json(os.path.join(edir, EXECUTION_FILE), meta)
    cached = _read_json(os.path.join(edir, ISSUE_FILE))
    if not cached or cached.get("ref") != meta["issue_ref"]:
        fetcher = issue_fetcher or (lambda url, ref: fetch_issue(url, ref, root))
        _write_json(os.path.join(edir, ISSUE_FILE), fetcher(repo_url, meta["issue_ref"]))

    exe = Execution(root, eid, transport=transport)
    outbox = Outbox(exe.cfg.outbox_dir)
    if outbox.pending():
        outbox.drain_to(transport)
    # Running, with no container: execution.started would name one (container_name sdlc-<id>).
    try:
        res = outbox.send_or_queue(transport, ev.status_event(eid, "running", mode=MODE))
        if res.queued:
            say("Majordomo is unreachable (or needs TENANT_ID and WORKSPACE_ID that match the repo): "
                "the running status is queued.")
    except Rejected as e:
        say(f"warning: Majordomo did not take the running status ({e.code}): {e}")
    try:
        syncer.restore(exe.store, transport, exe.cfg, say=say)
    except (TransportError, ValueError, OSError) as e:
        say(f"warning: couldn't restore the latest files from Majordomo: {e}")
    say(f"Ready: execution id {eid}, branch {meta['branch']}. Next: {CMD}spec {eid}")
    return eid


# ---- begin / end: one generation run ------------------------------------------------
def upstream_digests(store: VersionStore, stage: str) -> Dict[str, str]:
    """{upstream stage: digest} as on disk now (shell.py StageShell._upstream_digests):
    each upstream review file's digest, or north's when that file is unchanged."""
    out: Dict[str, str] = {}
    for upstream in ev.STAGES[:ev.STAGES.index(stage)]:
        sha = ev.file_sha256(store.abs_path(f"{upstream}/{REVIEW_FILE}"))
        if sha is None:
            continue
        v = store.latest(upstream) or {}
        recorded = next((f.get("sha256") for f in v.get("files") or [] if f.get("kind") == ev.KIND_REVIEW), None)
        if v.get("digest") and recorded == sha:
            out[upstream] = v["digest"]
        else:
            out[upstream] = ev.artifact_digest(upstream, sha, v.get("branch_sha"))
    return out


def _pending_path(exe: Execution, stage: str) -> str:
    return os.path.join(exe.dir, PENDING_DIR, f"{stage}.json")


def _mark_path(exe: Execution, stage: str) -> str:
    """Where the transcript position after the stage's last `end` / `reviewed` is kept."""
    return os.path.join(exe.dir, PENDING_DIR, f"{stage}.mark.json")


def _save_mark(exe: Execution, stage: str) -> None:
    m = usage.mark(exe.root, os.environ)
    try:
        if m:
            _write_json(_mark_path(exe, stage), m)
        elif os.path.isfile(_mark_path(exe, stage)):
            os.remove(_mark_path(exe, stage))             # a stale mark would point into another session
    except OSError:
        pass


def apply_usage(root: str, run: dict, since: Optional[datetime], split: bool,
                at: Optional[dict] = None) -> List[dict]:
    """Fill `run` with the model, tokens and session of the turns since the transcript position
    `at`, or, without a usable one, since the time `since`, read from the Claude Code transcript
    (usage.py). A run that used several models becomes one run per model,
    as the container records it -- or, with split=False, one run for the model that wrote the most
    output, carrying every model's tokens. A model already on the run (--model) is kept, and the
    run is not split. When the transcript can't be read the run keeps its zeros: a warning,
    never a failure."""
    totals, session_id, why = usage.collect(root, os.environ, since, at)
    if totals is None:
        say(f"warning: {why}; this run's token counts stay 0.")
        return [run]
    models = usage.by_output(totals)
    if not split or run.get("model"):
        run.update(usage.total(totals), model=run.get("model") or models[0], session_id=session_id)
        return [run]
    runs = []
    for i, model in enumerate(models):
        r = run if i == 0 else dict(run, run_id=str(uuid.uuid4()))
        r.update(totals[model], model=model, session_id=session_id)
        runs.append(r)
    return runs


def scaffold_majordomo(root: str) -> None:
    """Copy the plugin's templates and docs into <repo>/.majordomo/, never over a file that is
    already there. md-sdlc ships no SessionStart hook ("scaffold_hook": false), so that
    .majordomo/ only appears in repos where a stage runs; this is the only copy step, and the
    stage skills read these templates."""
    assets = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "majordomo")
    for sub in ("templates", "docs"):
        src = os.path.join(assets, sub)
        if not os.path.isdir(src):
            continue
        dst = os.path.join(root, ".majordomo", sub)
        for name in sorted(os.listdir(src)):
            target = os.path.join(dst, name)
            if not name.endswith(".md") or os.path.exists(target):
                continue
            try:
                os.makedirs(dst, exist_ok=True)
                shutil.copyfile(os.path.join(src, name), target)
            except OSError as e:
                say(f"warning: couldn't copy {name} into {dst}: {e}")


def cmd_begin(exe: Execution, stage: str, model: str = "", refresh: bool = False, issue_fetcher=None) -> None:
    if refresh and stage not in REFRESH_STAGES:
        raise MdsyncError("--refresh-issue is only for the spec stage (/md-sdlc:spec).")
    exe.check_branch()
    if (held := _held(exe, stage)):
        say(f"note: the {stage} run held since {held.get('at', '?')} was never committed; this run replaces it. "
            f"Its changes are still in the working tree, so they become part of this run's commit.")
    if refresh:
        settle_issue(exe, keep_stage=stage)     # another stage's unfinished refresh is not kept
        refresh_issue(exe, issue_fetcher, stage)   # this stage works from the issue as it is now
    else:
        settle_issue(exe)                       # an unfinished refresh's issue is not kept
    scaffold_majordomo(exe.root)
    # A fresh run must not carry the previous run's review into the new version.
    for name in (REVIEW_FILE, RUBRIC_FILE):
        try:
            os.remove(exe.store.abs_path(f"{stage}/{name}"))
        except OSError:
            pass
    run = ev.new_run(stage, ev.RUN_GENERATE)
    run["model"] = model
    based_on = upstream_digests(exe.store, stage)
    # The branch the run starts on: `end implementation` tells the user's branch from the agent's by it.
    pending = {"run": run, "based_on": based_on, "branch": gitops.current_branch(exe.root) or ""}
    if (at := usage.mark(exe.root, os.environ)):          # where this run's turns start in the transcript
        pending["usage_mark"] = at
    _write_json(_pending_path(exe, stage), pending)
    inputs = ", ".join(based_on) or "none"
    say(f"{stage}: run started (inputs recorded: {inputs}). Generate {stage}/{ARTIFACTS[stage]}, "
        f"then: mdsync end {exe.cfg.execution_id} {stage}")


HOLD_STAGES = ("implementation",)


def _held(exe: Execution, stage: str) -> Optional[dict]:
    """The `hold` record of the stage's unfinished run, or None when it is not held."""
    pending = _read_json(_pending_path(exe, stage))
    held = (pending or {}).get("held")
    return held if isinstance(held, dict) else None


def cmd_hold(exe: Execution, stage: str, model: str = "", git=gitops) -> dict:
    """The stage finished, but its code stays uncommitted for the user to look over: record this
    run's tokens now (the user's later turns are not part of it) and leave the version unsaved.
    `end` later commits the code and saves the version with the tokens recorded here."""
    if stage not in HOLD_STAGES:
        raise MdsyncError(f"only {', '.join(HOLD_STAGES)} can be held; {stage} has no code to leave uncommitted.")
    artifact = f"{stage}/{ARTIFACTS[stage]}"
    if not os.path.isfile(exe.store.abs_path(artifact)):
        raise MdsyncError(f"{artifact} does not exist under {exe.dir} -- generate it first.")
    pending = _read_json(_pending_path(exe, stage))
    if pending is None:
        raise MdsyncError(f"no `begin` was recorded for {stage}, so there is no run to hold -- "
                          f"run: mdsync begin {exe.cfg.execution_id} {stage}")
    finish = f"{CMD}implement {exe.cfg.execution_id} --commit"
    if isinstance(pending.get("held"), dict):
        say(f"{stage}: this run is already held (since {pending['held'].get('at', '?')}); its token counts "
            f"are kept as they were. When the changes are ready: {finish}")
        return pending["held"]
    # As `end` would: the agent's own branch and commits go back onto the execution's branch now,
    # while the branch HEAD is on can only be the agent's (see cmd_end).
    if pending.get("branch") == exe.branch:
        for note in git.reclaim_branch(exe.root, exe.branch, exe.cfg.execution_id):
            say(note)
    cur = git.current_branch(exe.root)
    if cur != exe.branch:
        say(f"warning: you are on {cur or 'a detached HEAD'}, not {exe.branch}; switch to {exe.branch} before "
            f"committing -- `end` commits only there.")
    run = pending["run"]
    if model:
        run["model"] = model
    runs = apply_usage(exe.root, run, usage.parse_time(run.get("started_at")), split=True,
                       at=pending.get("usage_mark"))
    pending["held"] = {"at": ev.now_utc(), "runs": runs}
    _write_json(_pending_path(exe, stage), pending)
    say(f"{stage}: run held -- the code changes are left uncommitted on {exe.branch} and no version is saved "
        f"yet. Look over or edit them (git diff), then: {finish} (or: mdsync end {exe.cfg.execution_id} {stage}). "
        f"Until then the review, sync and PR see only the last saved version.")
    return pending["held"]


def cmd_end(exe: Execution, stage: str, model: str = "", git=gitops) -> dict:
    artifact = f"{stage}/{ARTIFACTS[stage]}"
    if not os.path.isfile(exe.store.abs_path(artifact)):
        raise MdsyncError(f"{artifact} does not exist under {exe.dir} -- generate it first.")
    pending = _read_json(_pending_path(exe, stage))
    if pending is None:
        say(f"warning: no `begin` was recorded for {stage}; its inputs are taken as they are now.")
        pending = {"run": ev.new_run(stage, ev.RUN_GENERATE), "based_on": upstream_digests(exe.store, stage)}
    run, based_on = pending["run"], pending.get("based_on") or {}
    held = pending.get("held") if isinstance(pending.get("held"), dict) else None
    root = exe.root
    if stage == "implementation":
        # reclaim_branch deletes the branch HEAD is on, so it runs only when the run started on the
        # execution's branch: any other branch is then the agent's. One the run started on is the user's.
        # A held run was reclaimed by `hold`, right after the agent finished: since then the user may have
        # switched branches themselves, and their branch must not be taken for the agent's.
        if pending.get("branch") == exe.branch and not held:
            for note in git.reclaim_branch(root, exe.branch, exe.cfg.execution_id):
                say(note)
        cur = git.current_branch(root)
        if cur != exe.branch:
            raise MdsyncError(
                f"you are on {cur or 'a detached HEAD'}, not {exe.branch} -- this execution's branch -- so nothing "
                f"was committed and no version was saved. Switch to {exe.branch} (git checkout carries uncommitted "
                f"changes along; cherry-pick any commits made on {cur or 'HEAD'} that belong to this run), then run: "
                f"mdsync end {exe.cfg.execution_id} implementation")
    if held and held.get("runs"):
        # Held: the run's tokens were counted when the stage finished, before the user's own turns.
        runs = held["runs"]
        if model and len(runs) == 1:
            runs[0]["model"] = model
        say(f"{stage}: committing the run held since {held.get('at', '?')}, with the token counts recorded then.")
    else:
        if model:
            run["model"] = model
        runs = apply_usage(root, run, usage.parse_time(run.get("started_at")), split=True,
                           at=pending.get("usage_mark"))

    branch_sha = git.head_sha(root)
    if stage == "implementation":
        sha, detail = git.commit_all(root, f"Implement {exe.issue_ref}", exe.cfg.execution_id, stage)
        if sha:
            branch_sha = sha
            say(f"Committed the changes on {exe.branch} ({sha[:8]}).")
        elif detail == "nothing to commit":
            say(f"warning: no code changes to commit on {exe.branch} (nothing outside .majordomo/ changed), "
                "so this version is only the implementation summary.")
        else:
            # Saving now would record HEAD, which holds none of this run's changes, as its code; and
            # each retry would save another such version. Stop with the pending run kept instead.
            raise MdsyncError(
                f"the changes on {exe.branch} could not be committed ({detail}), so no version was saved. "
                f"Fix the cause (git status shows what is staged), then run: "
                f"mdsync end {exe.cfg.execution_id} implementation")
    target_sha = None
    if stage in TARGET_SHA_STAGES:
        target_sha = git.remote_tip(root, exe.cfg.target_branch)
        if not target_sha:
            say(f"warning: couldn't read the tip of {exe.cfg.target_branch}; {stage} is saved without a target_sha.")

    files = [{"kind": ev.KIND_ARTIFACT, "path": artifact}]
    if stage == "unit-test" and os.path.isfile(exe.store.abs_path(SETUP_REPORT_PATH)):
        files.append({"kind": ev.KIND_SETUP_REPORT, "path": SETUP_REPORT_PATH})
    rec = exe.store.allocate(
        stage, model=runs[0].get("model", ""), **{f: sum(r[f] for r in runs) for f in ev.TOKEN_FIELDS},
        session_id=runs[0].get("session_id", ""), transcript=None,
        branch_sha=branch_sha, target_sha=target_sha, target_branch=exe.cfg.target_branch if target_sha else None,
        score=None, rubric_version=None, files=files, based_on=based_on, runs=runs)
    try:
        os.remove(_pending_path(exe, stage))
    except OSError:
        pass
    if stage in REFRESH_STAGES:
        keep_issue(exe, stage)                            # this version was built from issue.json as it is
    _save_mark(exe, stage)                                # the review of this version starts here
    reports = "; ".join(dict.fromkeys(exe.report_run(r) for r in runs))
    say(f"{stage} v{rec['version']} saved locally; {reports}. "
        f"Next: {CMD}review {exe.cfg.execution_id} {stage}")
    return rec


# ---- reviewed: one review run --------------------------------------------------------
def cmd_reviewed(exe: Execution, stage: str, model: str = "") -> dict:
    if (held := _held(exe, stage)):
        raise MdsyncError(f"the {stage} run held since {held.get('at', '?')} is not committed, so it has no version "
                          f"to review yet (the review would land on the previous one). Commit it first: "
                          f"{CMD}implement {exe.cfg.execution_id} --commit, then review again.")
    latest = exe.store.latest(stage)
    if latest is None:
        raise MdsyncError(f"no local version of {stage} -- run its command (and `mdsync end`) first.")
    review_path = exe.store.abs_path(f"{stage}/{REVIEW_FILE}")
    rubric = _read_json(exe.store.abs_path(f"{stage}/{RUBRIC_FILE}"))
    sha = ev.file_sha256(review_path)
    if sha is None or rubric is None:
        raise MdsyncError(f"{stage}/{REVIEW_FILE} and {stage}/{RUBRIC_FILE} must both exist -- "
                          f"run {CMD}review {exe.cfg.execution_id} {stage} first.")
    run = ev.new_run(stage, ev.RUN_REVIEW)
    run["model"] = model
    # A review has no `begin`: its turns are those since the version was saved or last reviewed,
    # from the transcript position `end` / `reviewed` left behind. Without a usable one (no mark,
    # or another session's) fall back to those times, which are cut to the second, so start a
    # second later: the turn that ran `mdsync end` (or the last `reviewed`) belongs to the earlier
    # run and must not be counted again.
    since = max(filter(None, [usage.parse_time(latest.get("created_at"))] +
                       [usage.parse_time(r.get("started_at")) for r in latest.get("runs") or []
                        if r.get("kind") == ev.RUN_REVIEW]), default=None)
    since = since + timedelta(seconds=1) if since else None
    # The version keeps one review run (set_review_result), so it can't be split by model.
    apply_usage(exe.root, run, since, split=False, at=_read_json(_mark_path(exe, stage)))
    # The version's digest is the review file this run wrote (events.artifact_digest).
    run["artifact_digest"] = ev.artifact_digest(stage, sha, latest.get("branch_sha"))
    score = rubric.get("score")
    files = [{"kind": ev.KIND_REVIEW, "path": f"{stage}/{REVIEW_FILE}"},
             {"kind": ev.KIND_RUBRIC, "path": f"{stage}/{RUBRIC_FILE}"}]
    exe.store.bump_revision(stage)
    rec = exe.store.set_review_result(stage, score=score if isinstance(score, (int, float)) else None,
                                      rubric_version=rubric.get("rubric_version") or None, files=files, run=run)
    _save_mark(exe, stage)                                # a later review starts here
    say(f"Review score: {rec['score']}. {stage} v{rec['version']} saved locally; {exe.report_run(run)}. "
        f"Next: {CMD}sync {exe.cfg.execution_id} {stage}")
    return rec


# ---- sync / status / restore ---------------------------------------------------------
def cmd_sync(exe: Execution, stage: Optional[str], git=gitops) -> List[dict]:
    exe.check_branch()
    if stage in (None, *HOLD_STAGES) and any(_held(exe, st) for st in HOLD_STAGES):
        say(f"note: an implementation run is held and not committed; only the last saved version is synced. "
            f"Commit it first with {CMD}implement {exe.cfg.execution_id} --commit to sync it.")
    # As in the container: syncing the implementation first pushes exactly its commit to sdlc-<id>.
    results = syncer.sync(exe.store, exe.transport, exe.cfg, stage=stage,
                          branch_sha_fn=lambda: git.head_sha(exe.root), say=say,
                          publish_fn=lambda sha: git.publish_commit(exe.root, exe.branch, sha))
    if any(r.get("reason") == "not_authenticated" for r in results):
        say(f"Majordomo needs a valid login -- {RELOGIN_HINT}, then sync again.")
    for code in dict.fromkeys(r.get("reason") for r in results):
        if code == "scope_required" or code in MISMATCH_HINTS:
            say(f"{scope_hint(code)}, then sync again.")
    impl = next((r for r in results if r["stage"] == "implementation"), None)
    if impl and impl.get("accepted"):
        say(f"To open the pull request: {CMD}raise-pr {exe.cfg.execution_id}")
    return results


# ---- raise-pr ------------------------------------------------------------------------
def parent_line(issue: Optional[dict]) -> str:
    """pullrequest.parent_line: "Part of #263" (owner/repo#263, or a Jira key) for a sub-issue, "" otherwise.
    Never "Closes": merging a sub-issue's PR must not close its parent."""
    parent = (issue or {}).get("parent")
    ref = str(parent.get("ref") or "") if isinstance(parent, dict) else ""
    if not ref:
        return ""
    if ref.isdigit():
        return f"Part of #{ref}"
    return f"Part of {ref}" if "#" in ref else f"Parent issue: {ref}"


def pr_body(exe: Execution, summary: str, score, issue: Optional[dict] = None) -> str:
    """pullrequest.pr_body's text: closes the issue (part of its parent, for a sub-issue), names the
    execution, carries the summary."""
    ref = exe.issue_ref
    lines = [f"Closes #{ref}" if ref.isdigit() else f"Issue: {ref}"]
    if parent_line(issue):
        lines.append(parent_line(issue))
    lines += ["", f"Majordomo execution: {exe.cfg.execution_id}"]
    if score is not None:
        lines.append(f"Review score: {score}")
    summary = (summary or "").strip()
    if summary:
        if len(summary) > MAX_PR_SUMMARY_CHARS:
            summary = summary[:MAX_PR_SUMMARY_CHARS].rstrip() + "\n\n[summary truncated]"
        lines += ["", "## Implementation summary", "", summary]
    return "\n".join(lines) + "\n"


def _pr_content(exe: Execution) -> Tuple[str, str]:
    """(title, body) of the PR: the issue's title, and pr_body over the implementation summary."""
    issue = _read_json(os.path.join(exe.dir, ISSUE_FILE)) or {}
    title = f"Implement {exe.issue_ref}" + (f": {issue['title']}" if issue.get("title") else "")
    try:
        with open(exe.store.abs_path(f"implementation/{ARTIFACTS['implementation']}"), encoding="utf-8") as f:
            summary = f.read()
    except OSError:
        summary = ""
    score = (exe.store.latest("implementation") or {}).get("score")
    return title, pr_body(exe, summary, score, issue)


def _open_github_pr(exe: Execution, owner: str, repo: str, token: str, http) -> Tuple[str, str]:
    base, head = exe.cfg.target_branch, exe.branch
    api = f"{GITHUB_API}/repos/{owner}/{repo}/pulls"
    query = urllib.parse.urlencode({"state": "open", "head": f"{owner}:{head}", "base": base})
    found = _host(http, GITHUB, "GET", f"{api}?{query}", token)
    if isinstance(found, list) and found:
        return "exists", str(found[0].get("html_url") or "")
    title, body = _pr_content(exe)
    pr = _host(http, GITHUB, "POST", api, token, {"title": title, "head": head, "base": base, "body": body})
    return "created", str((pr or {}).get("html_url") or "")


def _open_bitbucket_pr(exe: Execution, workspace: str, repo: str, token: str, http) -> Tuple[str, str]:
    base, head = exe.cfg.target_branch, exe.branch
    api = f"{BITBUCKET_API}/repositories/{workspace}/{repo}/pullrequests"
    q = f'source.branch.name="{head}" AND destination.branch.name="{base}"'
    found = _host(http, BITBUCKET, "GET", f"{api}?state=OPEN&q={urllib.parse.quote(q)}", token)
    values = (found or {}).get("values") if isinstance(found, dict) else None
    if values:
        return "exists", _href(values[0])
    title, body = _pr_content(exe)
    pr = _host(http, BITBUCKET, "POST", api, token,
               {"title": title, "description": body, "source": {"branch": {"name": head}},
                "destination": {"branch": {"name": base}}})
    return "created", _href(pr)


def open_pull_request(exe: Execution, http=None, run=subprocess.run) -> Tuple[str, str]:
    """(state, text) as pullrequest.open_pull_request, over the GitHub or Bitbucket REST API:
    "exists" or "created" (text = the PR url), or "failed" (text = why). An open PR for the
    branch is reused."""
    repo = parse_repo(exe.cfg.repo_url)
    if not repo:
        return "failed", f"{exe.cfg.repo_url} is not on GitHub or Bitbucket Cloud, so no PR can be opened from here"
    provider, owner, name = repo
    token = repo_token(provider, exe._env, exe.root, run)
    if not token:
        return "failed", TOKEN_HINTS[provider]
    opener = _open_bitbucket_pr if provider == BITBUCKET else _open_github_pr
    try:
        return opener(exe, owner, name, token, http or _http_json)
    except HttpError as e:
        return "failed", _hint(e, HOST_NAMES[provider])


def cmd_raise_pr(exe: Execution, git=gitops, opener=open_pull_request) -> str:
    """shell.py raise_pr: push sdlc-<id> and open its PR. Needs only commits beyond the target;
    review and sync state are not checked here (north's gate checks them on the PR)."""
    exe.check_branch()
    settle_issue(exe)                                     # the PR title is the saved spec's issue
    branch, target = exe.branch, exe.cfg.target_branch
    ahead = git.commits_ahead(exe.root, branch, target)
    if ahead is None:
        raise MdsyncError(f"couldn't compare {branch} with {target} on origin, so no PR was opened.")
    if ahead == 0:
        raise MdsyncError(f"nothing to raise: {branch} has no commits beyond {target} -- "
                          f"run {CMD}implement first.")
    if any(_held(exe, st) for st in HOLD_STAGES):
        say(f"note: an implementation run is held and not committed, so its changes are not part of the PR; "
            f"commit it first with {CMD}implement {exe.cfg.execution_id} --commit.")
    elif git.has_uncommitted(exe.root):
        say(f"note: there are uncommitted changes; they are not part of the PR (only commits on {branch} are pushed).")
    pushed, detail = git.push_branch(exe.root, branch)
    if not pushed:
        raise MdsyncError(f"couldn't push {branch}: {detail}. No PR opened.")
    say(f"Pushed {branch} ({ahead} commit{'s' if ahead != 1 else ''}).")
    state, url = opener(exe)
    if state not in ("created", "exists") or not url:
        raise MdsyncError(f"no PR opened: {url or 'no PR url returned'}")
    say(f"Opened PR: {url}" if state == "created" else f"PR already open: {url}")
    # Tell north which PR belongs to this execution; queued if it can't be reached now.
    event = ev.pull_request_event(exe.cfg.execution_id, url, branch=branch, target_branch=target, mode=MODE)
    try:
        if Outbox(exe.cfg.outbox_dir).send_or_queue(exe.transport, event).queued:
            say("Majordomo is unreachable (or needs TENANT_ID and WORKSPACE_ID that match the repo): "
                "the PR is recorded on a later sync or raise-pr.")
    except (Rejected, MdsyncError) as e:
        say(f"warning: the PR was not recorded in Majordomo: {e}")
    return url


def _fmt(v) -> str:
    return "-" if v in (None, "", []) else str(v)


def render_status(data: dict, store: VersionStore) -> List[str]:
    """The /status summary: what north holds, with local versions not yet synced marked."""
    d = data or {}
    approvals = d.get("approvals") or []
    lines = [f"execution status : {_fmt(d.get('execution_status'))}",
             f"approval         : {_fmt(d.get('approval_status'))} ({len(approvals)} of "
             f"{_fmt(d.get('approval_quorum'))} needed)",
             f"plan target_sha  : {_fmt(d.get('target_sha'))}", "",
             f"{'stage':<15} {'Majordomo (latest version)':<34} local"]
    stages = d.get("stages") or {}
    if isinstance(stages, list):
        stages = {s.get("stage"): s for s in stages if isinstance(s, dict)}
    for stage in ev.STAGES:
        s = stages.get(stage) or {}
        north_v = f"v{s['version']} score {_fmt(s.get('score'))}" if s.get("version") else "-"
        latest = store.latest(stage)
        local = "" if latest is None else f"v{latest['version']}" + ("" if latest["synced"] else "  UNSYNCED")
        lines.append(f"{stage:<15} {north_v:<34} {local}")
    return lines            # missing and out-of-sync stages: syncer.report_sync_status (GET .../sync-status)


# ---- the mode (writing standard) of spec and plan --------------------------------------
# The same EXEC/settings.json as the container (majordomo-ai-sdlc's sdlc/adapter/headless.py):
#   {"writing_standard": "fast"}               spec and plan (/md-sdlc:start ... --fast)
#   {"stages": {"spec": "fast"}}               one stage (/md-sdlc:spec --fast); a stage's own
#                                              entry wins, and "normal" there means the normal skill
SETTINGS_FILE = "settings.json"
NORMAL_MODE = "normal"
MODES = (NORMAL_MODE, "fast", "ste100")
MODE_STAGES = ("spec", "plan")
MODE_SKILLS = {
    "spec": {NORMAL_MODE: "md-specification", "fast": "md-specification-fast", "ste100": "md-specification-ste100"},
    "plan": {NORMAL_MODE: "md-planning", "fast": "md-planning-fast", "ste100": "md-planning-ste100"},
}
MODE_TEMPLATE_SUFFIX = {NORMAL_MODE: "", "fast": "-fast", "ste100": "-ste100"}


def read_settings(edir: str) -> dict:
    try:
        with open(os.path.join(edir, SETTINGS_FILE), encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _mode_value(value) -> str:
    return value.strip().lower() if isinstance(value, str) else ""


def stage_mode(edir: str, stage: str) -> str:
    """normal, fast or ste100 for spec or plan; a value this helper doesn't know is normal."""
    settings = read_settings(edir)
    stages = settings.get("stages")
    mode = (_mode_value(stages.get(stage)) if isinstance(stages, dict) else "") or \
        _mode_value(settings.get("writing_standard"))
    return mode if mode in MODES else NORMAL_MODE


def set_mode(edir: str, stage: Optional[str], mode: str) -> None:
    """One stage's mode, or (no stage) the mode of spec and plan, which also drops their own entries."""
    settings = read_settings(edir)
    stages = settings.get("stages") if isinstance(settings.get("stages"), dict) else {}
    if stage:
        stages = {**stages, stage: mode}
    else:
        settings["writing_standard"] = mode
        stages = {k: v for k, v in stages.items() if k not in MODE_STAGES}
    if stages:
        settings["stages"] = stages
    else:
        settings.pop("stages", None)
    os.makedirs(edir, exist_ok=True)
    with open(os.path.join(edir, SETTINGS_FILE), "w", encoding="utf-8") as f:
        f.write(json.dumps(settings, indent=2) + "\n")


def mode_line(edir: str, stage: str) -> str:
    mode = stage_mode(edir, stage)
    template = f".majordomo/templates/{stage}-template{MODE_TEMPLATE_SUFFIX[mode]}.md"
    return f"{stage}: {mode} -- skill {MODE_SKILLS[stage][mode]}, template {template}"


def split_mode_args(items: List[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """([execution-id], [spec|plan], [normal|fast|ste100]) of `mdsync mode`."""
    usage = "usage: mdsync mode [execution-id] [spec|plan] [normal|fast|ste100]"
    eid = stage = mode = None
    for item in items:
        low = item.strip().lower()
        if low in MODES and mode is None:
            mode = low
        elif is_stage(item) and stage is None:
            stage = resolve_stage(item)
            if stage not in MODE_STAGES:
                raise MdsyncError(f"only spec and plan have a mode; {stage} has one skill. {usage}")
        elif eid is None:
            eid = item
        else:
            raise MdsyncError(usage)
    return eid, stage, mode


def execution_mode(edir: str) -> str:
    """The mode of the execution as a whole ("writing_standard", set by /md-sdlc:start --fast):
    in a fast execution, ut-cases, implementation and unit-test run at low effort too."""
    mode = _mode_value(read_settings(edir).get("writing_standard"))
    return mode if mode in MODES else NORMAL_MODE


def cmd_mode(exe: Execution, stage: Optional[str], mode: Optional[str]) -> None:
    """With a mode: record it (for one stage, or for spec and plan). Always: print the mode,
    skill and template in effect, one line per stage, for the stage commands to follow; with no
    stage, then the execution's own mode as `execution: <mode>`."""
    if mode:
        set_mode(exe.dir, stage, mode)
    for s in ([stage] if stage else list(MODE_STAGES)):
        say(mode_line(exe.dir, s))
    if not stage:
        say(f"execution: {execution_mode(exe.dir)}")


def cmd_status(exe: Execution) -> None:
    try:
        data = exe.transport.get_status(exe.cfg.execution_id)
    except NotAuthenticated:
        raise MdsyncError(f"Majordomo rejected the request (not_authenticated) -- {RELOGIN_HINT}.")
    except ScopeRequired as e:
        raise MdsyncError(f"Majordomo refused the status request ({e.code}): {scope_hint(e.code)}.")
    except TransportUnavailable as e:
        raise MdsyncError(f"Majordomo is unreachable: {e}")
    except Rejected as e:
        raise MdsyncError(f"Majordomo refused the status request: {e}")
    for line in render_status(data, exe.store):
        say(line)
    syncer.report_sync_status(exe.transport, exe.cfg, say)


def cmd_restore(exe: Execution) -> None:
    try:
        syncer.restore(exe.store, exe.transport, exe.cfg, say=say)
    except NotAuthenticated:
        raise MdsyncError(f"Majordomo rejected the request (not_authenticated) -- {RELOGIN_HINT}.")
    except ScopeRequired as e:
        raise MdsyncError(f"restore failed ({e.code}): {scope_hint(e.code)}.")
    except (TransportError, ValueError) as e:
        raise MdsyncError(f"restore failed: {e}")


# ---- login / logout / whoami ---------------------------------------------------------
def _user_name(user: object) -> str:
    u = user if isinstance(user, dict) else {}
    return str(u.get("login") or u.get("display_name") or u.get("id") or "you")


def _drain_outbox(env: Mapping[str, str], root: Optional[str], api_url: str, token: str) -> None:
    """What could not reach north before the login goes out now (as node-cli's /login does)."""
    if not root:
        return
    outbox = Outbox(os.path.join(root, ".majordomo", "outbox"))
    if not outbox.pending():
        return
    tenant, workspace = scope(env, root)
    left, dropped = outbox.drain_to(RestTransport(api_url, token, tenant_id=tenant, workspace_id=workspace))
    say(f"Sent the queued events to Majordomo ({left} still waiting, {len(dropped)} refused).")


def cmd_login(env: Mapping[str, str], root: Optional[str], url: str = "", provider: str = "",
              device: bool = False, wait: bool = False, start: bool = False) -> Optional[dict]:
    if (env.get("MAJORDOMO_TOKEN") or "").strip():
        say("MAJORDOMO_TOKEN is set: it is sent to Majordomo as the bearer as it is, so there is nothing to log in.")
        return None
    # The sign-in is for this tenant and workspace: north writes the identity and the token's tenant from them.
    check_scope(env, root or os.getcwd())
    headers = scope_headers(env, root or os.getcwd())
    try:
        if device and wait:
            sess, api_url = mdlogin.device_wait(env, say)  # with the headers device_start stored
        elif wait:
            sess, api_url = mdlogin.browser_wait(env, say)  # opens the link browser_start printed
        else:
            base_env = dict(env, BACKEND_API_URL=url) if url else env
            api_url = api_base(base_env, root or os.getcwd(), load_credentials(env))
            if provider and provider not in mdlogin.PROVIDERS:
                raise MdsyncError(f"unknown provider {provider} -- use github or bitbucket")
            provider = provider or mdlogin.detect_provider(root) or "github"
            if provider == "bitbucket" and (device or not mdlogin.can_open_browser(env)):
                # north's Bitbucket sign-in (auth/bitbucket.go) has no device flow.
                raise MdsyncError("Bitbucket sign-in has no device flow, so it needs a browser on this machine -- "
                                  f"run {CMD}login --provider bitbucket where one can be opened")
            if device or not mdlogin.can_open_browser(env):
                if not device:
                    say("No browser can be opened here, so signing in with a device code.")
                mdlogin.device_start(env, api_url, provider, say, scope=headers)
                say("When you have entered the code, run: mdsync login --device --wait")
                return None
            timeout_s = (float(env.get("MAJORDOMO_LOGIN_TIMEOUT_MS") or 0) / 1000) or mdlogin.DEFAULT_TIMEOUT_S
            if start:                                   # print the link and exit; --wait opens the browser
                mdlogin.browser_start(env, api_url, provider, timeout_s, say, scope=headers)
                say("Next, run: mdsync login --wait (it opens the browser and waits for the sign-in)")
                return None
            sess = mdlogin.browser_login(api_url, provider, timeout_s, say, scope=headers)
    except mdlogin.LoginError as e:
        raise MdsyncError(f"login failed: {e}")
    path = mdlogin.save_credentials(env, sess["token"], sess.get("expires_at"), sess.get("user"), api_url)
    say(f"Logged in as {_user_name(sess.get('user'))} at {api_url} (session saved in {path}).")
    _drain_outbox(env, root, api_url, str(sess["token"]))
    return sess


def cmd_logout(env: Mapping[str, str], root: Optional[str]) -> None:
    creds = load_credentials(env)
    if not creds:
        say("Not logged in.")
        return
    try:
        api_url = creds.get("api_url") or api_base(env, root or os.getcwd(), creds)
        revoked = mdlogin.logout(env, api_url, str(creds["token"]), scope=scope_headers(env, root or os.getcwd()))
    except MdsyncError:
        revoked = False
    mdlogin.clear_credentials(env)
    say("Logged out." + ("" if revoked else " (Majordomo didn't confirm the sign-out; the session was removed locally.)"))


def cmd_whoami(env: Mapping[str, str]) -> None:
    """Who the stored login is, never the token."""
    if (env.get("MAJORDOMO_TOKEN") or "").strip():
        say("MAJORDOMO_TOKEN is set and is used instead of any stored login.")
    creds = load_credentials(env)
    if not creds:
        say(f"Not logged in -- {LOGIN_HINT}.")
        return
    user = creds.get("user") if isinstance(creds.get("user"), dict) else {}
    expiry = creds.get("expires_at") or "never"
    state = "EXPIRED" if is_expired(creds.get("expires_at")) else "valid"
    say(f"login    : {_user_name(user)} ({user.get('provider') or '-'})")
    say(f"Majordomo: {creds.get('api_url') or '-'}")
    say(f"session  : {state}, expires {expiry}")


# ---- command line --------------------------------------------------------------------
def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="mdsync", description="Direct-User execution, run records and sync to Majordomo.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start", help="get or create the execution in Majordomo and check out sdlc-<id>",
                       usage="mdsync start [repo-url] <issue> [target-branch]")
    s.add_argument("items", nargs="+", metavar="[repo-url] issue [target-branch]",
                   help="repo-url defaults to the origin remote; target-branch to the repo policy's")
    # The execution id may be left out on its branch, sdlc-<id> (resolve_execution_id).
    for name in ("begin", "hold", "end", "reviewed"):
        s = sub.add_parser(name, usage=f"mdsync {name} [execution-id] <stage> [--model M]"
                           + (" [--refresh-issue]" if name == "begin" else ""))
        s.add_argument("items", nargs="*", metavar="[execution-id] stage")
        s.add_argument("--model", default="", help="the model that ran it, if known")
        if name == "begin":
            s.add_argument("--refresh-issue", action="store_true",
                           help="spec only (/md-sdlc:spec): fetch the issue again into issue.json first")
    sub.add_parser("sync", usage="mdsync sync [execution-id] [stage]").add_argument(
        "items", nargs="*", metavar="[execution-id] [stage]")
    sub.add_parser("mode", help="show or set the mode (normal, fast, ste100) of spec and plan",
                   usage="mdsync mode [execution-id] [spec|plan] [normal|fast|ste100]").add_argument(
        "items", nargs="*", metavar="[execution-id] [spec|plan] [mode]")
    for name, what in (("status", "what Majordomo holds"), ("restore", "fetch Majordomo's latest files"),
                       ("raise-pr", "push sdlc-<id> and open its pull request"),
                       ("id", "print the execution id (given, or from the branch name)")):
        sub.add_parser(name, help=what, usage=f"mdsync {name} [execution-id]").add_argument(
            "items", nargs="*", metavar="[execution-id]")
    s = sub.add_parser("login", help="sign in to Majordomo with your git provider")
    s.add_argument("--url", default="", help="Majordomo's API base, e.g. http://127.0.0.1:8000/sdlc/v1 (stored with the login)")
    s.add_argument("--provider", default="", help="github or bitbucket (default: from the origin remote)")
    s.add_argument("--device", action="store_true", help="sign in with a code on another device (no browser)")
    s.add_argument("--start", action="store_true",
                   help="print the browser sign-in link and exit; then run --wait to open the browser and wait")
    s.add_argument("--wait", action="store_true",
                   help="after --start: open the browser and wait; with --device: wait for the code to be entered")
    sub.add_parser("logout", help="sign out in Majordomo and remove the session here")
    sub.add_parser("whoami", help="the stored login (never the token)")
    args = p.parse_args(argv)

    try:
        if args.cmd in ("login", "logout", "whoami"):
            try:
                root: Optional[str] = repo_root()
            except MdsyncError:
                root = None                             # signing in needs no repo
            if args.cmd == "login":
                cmd_login(os.environ, root, args.url, args.provider, args.device, args.wait, args.start)
            elif args.cmd == "logout":
                cmd_logout(os.environ, root)
            else:
                cmd_whoami(os.environ)
            return 0
        root = repo_root()
        if args.cmd == "start":
            check_scope(os.environ, root)
            repo_url, issue, target_branch = split_start_args(args.items, root)
            cmd_start(repo_url, issue, root, north(os.environ, root), target_branch=target_branch)
            return 0
        if args.cmd == "mode":
            given, stage, mode = split_mode_args(args.items)
            cmd_mode(Execution(root, resolve_execution_id(root, given)), stage, mode)
            return 0
        given, stage = split_id_and_stage(args.cmd, args.items)
        exe = Execution(root, resolve_execution_id(root, given))
        if args.cmd == "id":
            say(exe.cfg.execution_id)
        elif args.cmd == "begin":
            cmd_begin(exe, stage, args.model, refresh=args.refresh_issue)
        elif args.cmd == "hold":
            cmd_hold(exe, stage, args.model)
        elif args.cmd == "end":
            cmd_end(exe, stage, args.model)
        elif args.cmd == "reviewed":
            cmd_reviewed(exe, stage, args.model)
        elif args.cmd == "sync":
            results = cmd_sync(exe, stage)
            return 0 if all(r.get("accepted") or r.get("queued") for r in results) else 1
        elif args.cmd == "status":
            cmd_status(exe)
        elif args.cmd == "restore":
            cmd_restore(exe)
        elif args.cmd == "raise-pr":
            cmd_raise_pr(exe)
        return 0
    except MdsyncError as e:
        say(f"error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
