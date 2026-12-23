"""
gitops.py -- the few git operations the controller itself performs on the
working repo (spec Part 3 §3.9): read HEAD, read the live tip of the target
branch (recorded as `target_sha` when a plan completes), commit the agent's
work with the audit trailers, (for /sync implementation) push the synced commit,
and (for /raise-pr) count the branch's commits beyond the target and push the
execution branch.

Authentication comes from the environment (entrypoint.sh exports GIT_ASKPASS,
which answers git's prompts from REPO_TOKEN), so no token is ever put in a URL
or argv here. Every function is best-effort and returns a value rather than
raising: a git hiccup must not lose a stage's artifact.
"""
from __future__ import annotations

import os
import subprocess
from typing import Dict, Optional, Tuple

TRAILER_EXECUTION = "Majordomo-Execution"
TRAILER_STAGE = "Majordomo-Stage"
# The controller's own bookkeeping (artifacts, state, outbox) is not part of the
# user's change set, and a .env holds secrets (the launcher reads REPO_TOKEN /
# AGENT_TOKEN from one), so neither is ever committed.
EXCLUDES = (":(exclude).majordomo", ":(exclude,glob)**/.env")


def _git(cwd: str, *args: str, timeout: int = 60, env: Optional[Dict[str, str]] = None) -> Tuple[int, str, str]:
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})})
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", str(exc)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def head_sha(cwd: str) -> Optional[str]:
    rc, out, _ = _git(cwd, "rev-parse", "HEAD")
    return out if rc == 0 and out else None


def current_branch(cwd: str) -> Optional[str]:
    rc, out, _ = _git(cwd, "symbolic-ref", "--short", "-q", "HEAD")
    return out if rc == 0 and out else None


def remote_tip(cwd: str, branch: str) -> Optional[str]:
    """The live tip of `branch` on origin, or None if it can't be read (no
    network, no such branch). Recorded as `target_sha` when a plan completes."""
    rc, out, _ = _git(cwd, "ls-remote", "--heads", "origin", f"refs/heads/{branch}", timeout=60)
    if rc != 0 or not out:
        return None
    return out.split()[0]


def _add_excludes(cwd: str) -> Tuple[str, ...]:
    """EXCLUDES for `git add`, without the .majordomo one when .gitignore already ignores that
    folder: git takes an exclude naming an ignored path as a request to add it, prints "paths
    are ignored" and exits 1, though it has staged everything else."""
    if _git(cwd, "check-ignore", "-q", ".majordomo")[0] == 0:
        return tuple(e for e in EXCLUDES if e != ":(exclude).majordomo")
    return EXCLUDES


def commit_all(cwd: str, message: str, execution_id: str, stage: str) -> Tuple[Optional[str], str]:
    """Commit every change in the working tree (except .majordomo/ and .env) with the
    Majordomo-Execution / Majordomo-Stage trailers. Returns (new HEAD sha or
    None when there was nothing to commit, detail)."""
    rc, _, err = _git(cwd, "add", "-A", "--", ".", *_add_excludes(cwd))
    if rc != 0:
        return None, f"git add failed: {err}"
    rc, _, _ = _git(cwd, "diff", "--cached", "--quiet")
    if rc == 0:
        return None, "nothing to commit"
    ident: list = []
    if _git(cwd, "config", "user.email")[1] == "":
        ident = ["-c", "user.name=Majordomo", "-c", "user.email=majordomo@localhost"]
    body = f"{message}\n\n{TRAILER_EXECUTION}: {execution_id}\n{TRAILER_STAGE}: {stage}\n"
    rc, _, err = _git(cwd, *ident, "commit", "-q", "-m", body)
    if rc != 0:
        return None, f"git commit failed: {err}"
    return head_sha(cwd), "committed"


def _branch_tip(cwd: str, branch: str) -> Optional[str]:
    rc, out, _ = _git(cwd, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")
    return out if rc == 0 and out else None


def _is_ancestor(cwd: str, older: str, newer: str) -> bool:
    return _git(cwd, "merge-base", "--is-ancestor", older, newer)[0] == 0


def reclaim_branch(cwd: str, branch: str, execution_id: str) -> list:
    """Put the repo back on `branch` after an implementation run, as the agent was told to leave it.

    md-implementation makes its own hub (`feature/sdlc-<id>`) and work (`sdlc-work/<id>`) branches and
    commits there, whatever the prompt says. The commits would then never reach `branch` (the only
    branch the controller commits to and pushes) and would include `.majordomo/`. So when HEAD is not on
    `branch`: switch back to it, undo the agent's commits but keep their changes in the working tree (the
    controller commits those next, minus `.majordomo/`) and delete the agent's local branches, whose
    content is then in the working tree. Does nothing when HEAD is still on `branch`. Returns notes to
    show the user; a git failure or a diverged history leaves things as they are and says so."""
    tip, head, cur = _branch_tip(cwd, branch), head_sha(cwd), current_branch(cwd)
    if not tip or not head or cur == branch:
        return []
    where = cur or head[:8]
    if not _is_ancestor(cwd, tip, head):
        return [f"warning: the agent left the repo on {where}, which is not built on {branch}; its changes "
                f"were left there and are not on {branch}."]
    safe = "".join(c if c.isalnum() or c in "-_/" else "-" for c in execution_id)
    agent_branches = [b for b in {cur, f"feature/sdlc-{safe}", f"sdlc-work/{safe}"}
                      if b and b != branch and (t := _branch_tip(cwd, b)) and _is_ancestor(cwd, t, head)]
    rc, _, err = _git(cwd, "checkout", "-q", "-B", branch)         # branch -> HEAD, keeps the working tree
    if rc != 0:
        return [f"warning: couldn't switch back to {branch}: {err}"]
    rc, _, err = _git(cwd, "reset", "-q", "--mixed", tip)          # undo the agent's commits, keep their files
    if rc != 0:
        return [f"warning: couldn't undo the agent's commits on {branch}: {err}"]
    for b in agent_branches:
        _git(cwd, "branch", "-D", b)
    return [f"note: the agent made its own branch ({where}) and commits despite being told not to; moved its "
            f"changes back onto {branch} as uncommitted changes. If it also pushed that branch, the remote "
            "copy is left alone."]


def set_upstream(cwd: str, branch: str) -> bool:
    """Make `branch` track origin's branch of the same name. Written as config, so it
    works before this clone has fetched refs/remotes/origin/<branch>."""
    return (_git(cwd, "config", f"branch.{branch}.remote", "origin")[0] == 0
            and _git(cwd, "config", f"branch.{branch}.merge", f"refs/heads/{branch}")[0] == 0)


def own_upstream(cwd: str, branch: str) -> Optional[str]:
    """Keep `branch` from tracking any branch but its own on origin.

    A branch made with `git checkout -b <branch> origin/<target>` tracks origin/<target> (git's
    default), so an editor's Push / Sync Changes -- or `git push origin HEAD:<target>`, which git's own
    error suggests for a plain `git push` -- sends the execution's commits straight to the target
    branch. When `branch` tracks another branch, point it at origin/<branch> if this clone knows that
    branch, else remove the upstream (the first /sync implementation or /raise-pr sets it). Returns a
    note for the user when it changed something, None when there was nothing to change."""
    remote = _git(cwd, "config", "--get", f"branch.{branch}.remote")[1]
    merge = _git(cwd, "config", "--get", f"branch.{branch}.merge")[1]
    if not merge or (remote == "origin" and merge == f"refs/heads/{branch}"):
        return None
    was = f"{remote}/{merge[len('refs/heads/'):]}" if merge.startswith("refs/heads/") else f"{remote} {merge}"
    if _git(cwd, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}")[0] == 0:
        if not set_upstream(cwd, branch):
            return f"warning: {branch} tracks {was} and couldn't be pointed at origin/{branch}."
        now = f"it now tracks origin/{branch}"
    else:
        if _git(cwd, "branch", "--unset-upstream", branch)[0] != 0:
            return f"warning: {branch} tracks {was} and that upstream couldn't be removed."
        now = f"it has no upstream until /sync implementation or /raise-pr pushes it to origin/{branch}"
    return (f"note: {branch} was tracking {was}, so a Push / Sync in your editor would have sent its "
            f"commits to that branch; {now}.")


def commits_ahead(cwd: str, branch: str, target: str) -> Optional[int]:
    """How many commits `branch` has that origin's `target` does not, or None
    if that can't be read (no network, no such branch). /raise-pr needs > 0."""
    _git(cwd, "fetch", "-q", "origin", f"refs/heads/{target}:refs/remotes/origin/{target}", timeout=120)
    rc, out, _ = _git(cwd, "rev-list", "--count", f"refs/remotes/origin/{target}..refs/heads/{branch}")
    if rc != 0 or not out.isdigit():
        return None
    return int(out)


def has_uncommitted(cwd: str) -> bool:
    """True if the working tree has changes (outside .majordomo/ and .env) that are not committed."""
    rc, out, _ = _git(cwd, "status", "--porcelain", "--", ".", *EXCLUDES)
    return rc == 0 and bool(out)


def push_branch(cwd: str, branch: str) -> Tuple[bool, str]:
    """Push the execution branch with REPO_TOKEN (via GIT_ASKPASS). Never
    forced: a diverged remote branch is reported, not overwritten."""
    rc, out, err = _git(cwd, "push", "-q", "--set-upstream", "origin", f"{branch}:{branch}", timeout=180)
    return rc == 0, (err or out or "pushed") if rc != 0 else "pushed"


def publish_commit(cwd: str, branch: str, sha: str) -> Tuple[str, str]:
    """Put `sha` on origin's `branch` before /sync records it as the implementation's
    branch_sha, so north never holds a commit nobody else can see. Pushes exactly that
    commit (not the local branch tip), never forced. Returns (state, detail), state being
    "already" (origin's branch is at it), "pushed" (fast-forwarded to it), "behind" (origin's
    branch already contains it and has moved on) or "failed" (detail says why)."""
    if (remote_tip(cwd, branch) or "").lower() == sha.lower():
        set_upstream(cwd, branch)                       # origin has the branch now: track it, never the target
        return "already", f"{branch} is at {sha[:8]}"
    rc, out, err = _git(cwd, "push", "-q", "origin", f"{sha}:refs/heads/{branch}", timeout=180)
    if rc == 0:
        set_upstream(cwd, branch)
        return "pushed", f"pushed {sha[:8]} to {branch}"
    detail = err or out or "git push failed"
    remote = f"refs/remotes/origin/{branch}"
    if _git(cwd, "fetch", "-q", "origin", f"+refs/heads/{branch}:{remote}", timeout=120)[0] == 0:
        if _is_ancestor(cwd, sha, remote):
            return "behind", (f"origin's {branch} already contains {sha[:8]} and has newer commits; north will "
                              "report code_changed until they are implemented, reviewed and synced")
        if not _is_ancestor(cwd, remote, sha):          # not a fast-forward: the branch diverged
            return "failed", (f"origin's {branch} has commits that {sha[:8]} is not built on (someone else pushed "
                              f"to it); bring them in, then re-run /implement, /review and /sync implementation")
    return "failed", detail
