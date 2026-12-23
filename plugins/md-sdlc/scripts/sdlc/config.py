"""
config.py -- the controller's inputs, read from the environment (spec Part 3 §3.4).

`load()` validates everything and raises one `ConfigError` that lists ALL the
missing/invalid variables at once. Secrets are never printed: not in the error
text, not in `repr(cfg)`, not by `python -m sdlc.config --check`.

    python -m sdlc.config --check      # exit 0 ok, exit 2 with the message
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional

# Exit codes (spec §3.10, "proposed").
EXIT_OK = 0
EXIT_CONFIG = 2
EXIT_GIT_AUTH = 3
EXIT_ADAPTER = 4

MODES = ("centralized-container", "distributed-container")
# CONTROLLER_ROLE: `stages` (Container A, the default) runs the stages and owns the
# local state and north; `review` (Container B, sdlc-review-<id>) only runs reviews.
ROLE_STAGES, ROLE_REVIEW = "stages", "review"
ROLES = (ROLE_STAGES, ROLE_REVIEW)
TRANSPORTS = ("rest", "kafka")
SUPPORTED_TRANSPORTS = ("rest",)

DEFAULT_AGENT_CWD = "/workspace/repo"
DEFAULT_CONTROLLER_PORT = 9009
DEFAULT_CONTROLLER_SCRIPT = "controller_oneshot.py"
DEFAULT_MAX_INLINE_BYTES = 1048576  # spec says "TBD"; 1 MiB is a working default
# The CLI copies its current /login token here before it `docker start`s a stopped
# container (node-cli writeApiToken): the env still holds the token of /start.
DEFAULT_API_TOKEN_FILE = "/tmp/majordomo_api_token"
# Likewise the host's current Claude Code token (node-cli writeAgentToken): the
# env's AGENT_TOKEN is the one of /start, and those expire within hours.
DEFAULT_AGENT_TOKEN_FILE = "/tmp/majordomo_agent_token"

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_ISSUE_NUMBER_RE = re.compile(r"^\d+$")
_ISSUE_KEY_RE = re.compile(r"^[A-Z][A-Z0-9]+-\d+$")
# AGENT_* variables the controller itself interprets; the rest pass through.
_KNOWN_AGENT_VARS = ("AGENT_NAME", "AGENT_TOKEN", "AGENT_TOKEN_FILE", "AGENT_MODEL", "AGENT_CWD")


class ConfigError(Exception):
    """Every problem found, in one message. `.missing` and `.invalid` are lists
    of strings; neither ever contains a secret value."""

    def __init__(self, missing: List[str], invalid: List[str]):
        self.missing = list(missing)
        self.invalid = list(invalid)
        parts = []
        if self.missing:
            parts.append("missing required variable(s): " + ", ".join(self.missing))
        if self.invalid:
            parts.append("invalid: " + "; ".join(self.invalid))
        super().__init__("configuration error: " + " | ".join(parts))


@dataclass
class Config:
    execution_id: str
    mode: str
    repo_url: str
    target_branch: str
    agent_name: str
    transport: str
    issue_number: Optional[str] = None
    issue_key: Optional[str] = None
    backend_api_url: str = ""
    repo_token: str = field(default="", repr=False)
    agent_token: str = field(default="", repr=False)
    backend_api_token: str = field(default="", repr=False)
    # The tenant and workspace sent to north on every call (TENANT_ID, WORKSPACE_ID).
    # The platform north checks the repo's policy belongs to them; a local north needs neither.
    tenant_id: str = ""
    workspace_id: str = ""
    agent_model: Optional[str] = None
    agent_cwd: str = DEFAULT_AGENT_CWD
    controller_port: int = DEFAULT_CONTROLLER_PORT
    controller_script: str = DEFAULT_CONTROLLER_SCRIPT
    max_inline_bytes: int = DEFAULT_MAX_INLINE_BYTES
    image_ref: Optional[str] = None
    debug: bool = False
    role: str = ROLE_STAGES
    # Other AGENT_* variables, by full name (AGENT_FOO -> value). Not interpreted here.
    agent_env: Dict[str, str] = field(default_factory=dict, repr=False)

    @property
    def issue_ref(self) -> str:
        return self.issue_number or self.issue_key or ""

    @property
    def branch(self) -> str:
        return f"sdlc-{self.execution_id}"

    @property
    def is_reviewer(self) -> bool:
        return self.role == ROLE_REVIEW

    @property
    def transport_supported(self) -> bool:
        return self.is_reviewer or self.transport in SUPPORTED_TRANSPORTS

    @property
    def execution_dir(self) -> str:
        return os.path.join(self.agent_cwd, ".majordomo", "execution", self.execution_id)

    @property
    def outbox_dir(self) -> str:
        return os.path.join(self.agent_cwd, ".majordomo", "outbox")

    def redacted(self) -> Dict[str, object]:
        """Safe-to-log view: secrets replaced by '***' (or '' when unset)."""
        def mask(v: str) -> str:
            return "***" if v else ""
        return {
            "execution_id": self.execution_id, "mode": self.mode, "repo_url": self.repo_url,
            "repo_token": mask(self.repo_token), "target_branch": self.target_branch,
            "issue_ref": self.issue_ref, "agent_name": self.agent_name,
            "agent_token": mask(self.agent_token), "agent_model": self.agent_model,
            "transport": self.transport, "backend_api_url": self.backend_api_url,
            "backend_api_token": mask(self.backend_api_token),
            "tenant_id": self.tenant_id, "workspace_id": self.workspace_id, "agent_cwd": self.agent_cwd,
            "controller_port": self.controller_port, "controller_script": self.controller_script,
            "max_inline_bytes": self.max_inline_bytes, "image_ref": self.image_ref,
            "debug": self.debug, "agent_env": sorted(self.agent_env), "role": self.role,
        }


def _token_file(env: Mapping[str, str], var: str, default: str) -> str:
    """The token in the file `var` names (default `default`), or "" if absent or unreadable."""
    try:
        with open(_get(env, var) or default, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _get(env: Mapping[str, str], *names: str) -> str:
    """First non-blank value among `names` (primary name first, then aliases)."""
    for n in names:
        v = env.get(n)
        if v is not None and v.strip():
            return v.strip()
    return ""


def _truthy(v: str) -> bool:
    return v.strip().lower() in ("1", "true", "yes", "on")


def load(env: Mapping[str, str] = os.environ) -> Config:
    missing: List[str] = []
    invalid: List[str] = []

    role = _get(env, "CONTROLLER_ROLE") or ROLE_STAGES
    if role not in ROLES:
        invalid.append(f"CONTROLLER_ROLE must be one of {', '.join(ROLES)}")
    reviewer = role == ROLE_REVIEW

    def required(label: str, *names: str, reviewer_too: bool = False) -> str:
        """The reviewer clones nothing and never talks to north or git's remote,
        so it needs only what its agent needs."""
        v = _get(env, *names)
        if not v and (reviewer_too or not reviewer):
            missing.append(label)
        return v

    execution_id = required("EXECUTION_ID", "EXECUTION_ID", reviewer_too=True)
    mode = required("MODE", "MODE")
    repo_url = required("REPO_URL", "REPO_URL")
    repo_token = required("REPO_TOKEN", "REPO_TOKEN")
    target_branch = required("TARGET_BRANCH (or REPO_BRANCH)", "TARGET_BRANCH", "REPO_BRANCH")
    agent_name = required("AGENT_NAME", "AGENT_NAME", reviewer_too=True)
    # The token file is newer than the env when present (a restarted container).
    agent_token = (_token_file(env, "AGENT_TOKEN_FILE", DEFAULT_AGENT_TOKEN_FILE)
                   or required("AGENT_TOKEN (or CLAUDE_CODE_OAUTH_TOKEN / COPILOT_GITHUB_TOKEN)",
                               "AGENT_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN", "COPILOT_GITHUB_TOKEN", reviewer_too=True))
    transport = required("TRANSPORT", "TRANSPORT")

    if execution_id and not _ID_RE.match(execution_id):
        invalid.append("EXECUTION_ID must contain only letters, digits, '.', '_' and '-'")
    if mode and mode not in MODES:
        invalid.append(f"MODE must be one of {', '.join(MODES)}")
    if transport and transport not in TRANSPORTS:
        invalid.append(f"TRANSPORT must be one of {', '.join(TRANSPORTS)}")

    # Issue: exactly one of ISSUE_NUMBER / ISSUE_KEY.
    issue_number = _get(env, "ISSUE_NUMBER")
    issue_key = _get(env, "ISSUE_KEY")
    if issue_number and issue_key:
        invalid.append("set only one of ISSUE_NUMBER and ISSUE_KEY, not both")
    elif not issue_number and not issue_key:
        if not reviewer:
            missing.append("ISSUE_NUMBER or ISSUE_KEY")
    elif issue_number and not _ISSUE_NUMBER_RE.match(issue_number):
        invalid.append("ISSUE_NUMBER must be digits only")
    elif issue_key and not _ISSUE_KEY_RE.match(issue_key):
        invalid.append("ISSUE_KEY must look like ABC-123")

    # REST needs the north endpoint. The token from /login is optional: a standalone
    # north without authentication needs none, so none is sent (and a north that
    # does require one answers 401, which the shell explains).
    backend_api_url = _get(env, "BACKEND_API_URL").rstrip("/")
    # The token file is newer than the env when present (a restarted container).
    backend_api_token = _token_file(env, "BACKEND_API_TOKEN_FILE", DEFAULT_API_TOKEN_FILE) or _get(env, "BACKEND_API_TOKEN")
    if transport == "rest" and not reviewer:
        if not backend_api_url:
            missing.append("BACKEND_API_URL (TRANSPORT=rest)")
        elif not re.match(r"^https?://", backend_api_url):
            invalid.append("BACKEND_API_URL must start with http:// or https://")

    def int_var(name: str, default: int, lo: int, hi: Optional[int] = None) -> int:
        raw = _get(env, name)
        if not raw:
            return default
        try:
            n = int(raw)
        except ValueError:
            invalid.append(f"{name} must be an integer")
            return default
        if n < lo or (hi is not None and n > hi):
            invalid.append(f"{name} must be between {lo} and {hi}" if hi is not None
                           else f"{name} must be at least {lo}")
            return default
        return n

    controller_port = int_var("CONTROLLER_PORT", DEFAULT_CONTROLLER_PORT, 1, 65535)
    max_inline = int_var("MAX_INLINE_BYTES", DEFAULT_MAX_INLINE_BYTES, 1)

    if missing or invalid:
        raise ConfigError(missing, invalid)

    agent_env = {k: v for k, v in env.items()
                 if k.startswith("AGENT_") and k not in _KNOWN_AGENT_VARS and v.strip()}
    return Config(
        execution_id=execution_id, mode=mode, repo_url=repo_url, target_branch=target_branch,
        agent_name=agent_name, transport=transport,
        issue_number=issue_number or None, issue_key=issue_key or None,
        backend_api_url=backend_api_url, repo_token=repo_token, agent_token=agent_token,
        backend_api_token=backend_api_token,
        tenant_id=_get(env, "TENANT_ID"), workspace_id=_get(env, "WORKSPACE_ID"),
        agent_model=_get(env, "AGENT_MODEL") or None,
        agent_cwd=_get(env, "AGENT_CWD") or DEFAULT_AGENT_CWD,
        controller_port=controller_port,
        controller_script=_get(env, "CONTROLLER_SCRIPT") or DEFAULT_CONTROLLER_SCRIPT,
        max_inline_bytes=max_inline, image_ref=_get(env, "IMAGE_REF") or None,
        debug=_truthy(_get(env, "DEBUG")), agent_env=agent_env, role=role,
    )


def main(argv: Optional[List[str]] = None, env: Mapping[str, str] = os.environ) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m sdlc.config",
                                 description="Validate the controller's environment.")
    ap.add_argument("--check", action="store_true", required=True,
                    help="validate and exit (0 ok, 2 on a configuration error)")
    ap.parse_args(argv)
    try:
        cfg = load(env)
    except ConfigError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return EXIT_CONFIG
    if not cfg.transport_supported:
        print(f"ERROR: configuration error: TRANSPORT={cfg.transport} is not supported by this "
              f"image (supported: {', '.join(SUPPORTED_TRANSPORTS)})", file=sys.stderr)
        return EXIT_CONFIG
    print(f"config ok: role={cfg.role} execution={cfg.execution_id} mode={cfg.mode} agent={cfg.agent_name} "
          f"issue={cfg.issue_ref} branch={cfg.branch} transport={cfg.transport}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
