"""
usage.py -- a stage run's token usage, read from the agent's session transcript
(Claude Code or Codex; see `agent`).

The container gets a run's tokens from the agent's JSON result; in direct mode the work
runs inside the user's own session, so the only record is the transcript Claude Code
writes, one JSON line per content block, at

    <config dir>/projects/<project>/<session id>.jsonl      (config dir: $CLAUDE_CONFIG_DIR or ~/.claude)

Each assistant line carries message.id, message.model and message.usage. A response with
several content blocks is written as one line per block, every line repeating the whole
response's usage, so a response counts once, keyed by message.id (uuid is unique per line
and requestId is absent, so neither identifies a response). The last line is taken in case
a Claude Code version writes partial counts on the earlier ones; in the transcripts checked
the lines of one id were identical. Totals are per model.

Which responses belong to a stage run is decided by a position in the file, not the clock:
`mark` records how far the transcript has been written (at `begin`, at `end`, at each
review), and `collect` counts the responses whose last line lies after that mark. The mark
holds the session id and a byte offset of a complete line. When it can't be used (another
session's file, a file shorter than the offset, or no mark) the window falls back to
timestamps, which are only accurate to the second.

Sub-agents. A stage can run its work in a sub-agent with a fresh context (/md-sdlc:implement
does). Claude Code writes each sub-agent's turns to its own file beside the session's,

    <config dir>/projects/<project>/<session id>/subagents/agent-<agent id>.jsonl

in the same line format. `collect` adds the responses of every such file that ended inside
the run's time window (since the given time, up to now): a sub-agent's file is new for each
sub-agent, so there is no position to mark in it. Without a start time it counts none.

Codex (`agent` == "codex") writes its session to

    <codex home>/sessions/YYYY/MM/DD/rollout-<time>-<thread id>.jsonl   (codex home: $CODEX_HOME or ~/.codex)

and sets $CODEX_THREAD_ID for the commands it runs. Its usage lines are
{"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {...}}}},
a running total for the whole session (repeated lines repeat the same total), and each
turn's model is in the "turn_context" line before it. A window's usage is the growth of that
running total over the window, each step of growth counted for the model of the turn it
came in. The format is not documented by OpenAI; a file without these lines reads as having
no turns.

Never raises: a missing or unreadable transcript is reported as a reason string, and the
caller leaves the zeros.
"""
from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime, timezone
from typing import Dict, List, Mapping, Optional, Tuple

# transcript usage key -> the run's field (sdlc.events.TOKEN_FIELDS)
_FIELDS = {"input_tokens": "input_tokens", "output_tokens": "output_tokens",
           "cache_creation_input_tokens": "cache_creation_tokens",
           "cache_read_input_tokens": "cache_read_tokens"}
_SYNTHETIC = "<synthetic>"                      # Claude Code's own placeholder turns, not API calls


def agent(env: Mapping[str, str]) -> str:
    """The agent this helper runs under: "codex" when Codex set its thread id, else
    "claude-code". Codex is checked first because a Codex started from inside a Claude Code
    session inherits Claude Code's variables."""
    if (env.get("CODEX_THREAD_ID") or env.get("CODEX_SESSION_ID") or "").strip():
        return "codex"
    return "claude-code"

def _codex_home(env: Mapping[str, str]) -> str:
    return env.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")

def _codex_cwd(path: str) -> str:
    """The working directory a Codex rollout's first line (session_meta) records, or ""."""
    try:
        with open(path, "rb") as fh:
            rec = json.loads(fh.readline().decode("utf-8", errors="replace"))
        cwd = (rec.get("payload") or {}).get("cwd") if rec.get("type") == "session_meta" else None
        return cwd if isinstance(cwd, str) else ""
    except (OSError, ValueError, AttributeError):
        return ""

def _find_codex(root: str, env: Mapping[str, str], since: datetime) -> Optional[str]:
    """Codex's rollout for $CODEX_THREAD_ID, else the newest one started in `root` and
    touched since `since`."""
    sessions = os.path.join(_codex_home(env), "sessions")
    pattern = os.path.join(glob.escape(sessions), "**", "rollout-*.jsonl")
    tid = (env.get("CODEX_THREAD_ID") or env.get("CODEX_SESSION_ID") or "").strip()
    if tid and re.fullmatch(r"[0-9A-Za-z-]+", tid):
        hits = glob.glob(os.path.join(glob.escape(sessions), "**", f"rollout-*{tid}.jsonl"), recursive=True)
        if hits:
            return sorted(hits)[-1]
    want = os.path.normcase(os.path.abspath(root))
    newest: Tuple[float, Optional[str]] = (0.0, None)
    for f in glob.glob(pattern, recursive=True):
        try:
            m = os.path.getmtime(f)
        except OSError:
            continue
        if m < since.timestamp() or m <= newest[0]:
            continue
        cwd = _codex_cwd(f)
        if cwd and os.path.normcase(os.path.abspath(cwd)) == want:
            newest = (m, f)
    return newest[1]

_UUID_TAIL = re.compile(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})$")

def _session_id(path: str) -> str:
    """The session id in a transcript's name: Claude Code's <id>.jsonl, Codex's
    rollout-<time>-<id>.jsonl."""
    name = os.path.splitext(os.path.basename(path))[0]
    m = _UUID_TAIL.search(name) if name.startswith("rollout-") else None
    return m.group(1) if m else name

def _config_dir(env: Mapping[str, str]) -> str:
    return env.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def _slug(path: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def find_transcript(root: str, env: Mapping[str, str], since: datetime) -> Optional[str]:
    """The session's transcript. Codex: see _find_codex. Claude Code: by
    $CLAUDE_CODE_SESSION_ID when Claude Code sets it, else the newest one of the working
    repo's project folder touched since `since`."""
    if agent(env) == "codex":
        return _find_codex(root, env, since)
    projects = os.path.join(_config_dir(env), "projects")
    sid = (env.get("CLAUDE_CODE_SESSION_ID") or "").strip()
    if sid and re.fullmatch(r"[0-9A-Za-z-]+", sid):
        hits = glob.glob(os.path.join(glob.escape(projects), "*", f"{sid}.jsonl"))
        if hits:
            return hits[0]
    # The folder's case differs between launches on Windows (c-- and C--): match without case.
    want = _slug(os.path.abspath(root)).lower()
    newest: Tuple[float, Optional[str]] = (0.0, None)
    try:
        folders = [d for d in os.listdir(projects) if d.lower() == want]
    except OSError:
        return None
    for d in folders:
        for f in glob.glob(os.path.join(glob.escape(projects), d, "*.jsonl")):
            try:
                m = os.path.getmtime(f)
            except OSError:
                continue
            if m >= since.timestamp() and m > newest[0]:
                newest = (m, f)
    return newest[1]


def parse_time(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _complete_size(path: str) -> int:
    """Bytes of the transcript up to and including its last complete line: a line still being
    written has no newline yet and is left out, so a mark never lands inside one."""
    size = 0
    with open(path, "rb") as fh:
        for line in fh:
            if not line.endswith(b"\n"):
                break
            size += len(line)
    return size


def mark(root: str, env: Mapping[str, str]) -> Optional[Dict[str, object]]:
    """The transcript's position right now, {"session": id, "offset": bytes}, or None when
    there is no transcript to mark."""
    path = find_transcript(root, env, datetime.fromtimestamp(0, timezone.utc))
    if not path:
        return None
    try:
        return {"session": _session_id(path), "offset": _complete_size(path)}
    except OSError:
        return None


def _usable(m: Optional[Mapping[str, object]], path: str) -> Optional[int]:
    """The mark's offset if it was taken in this transcript and the file still reaches it."""
    if not isinstance(m, dict) or m.get("session") != _session_id(path):
        return None
    off = m.get("offset")
    if not isinstance(off, int) or isinstance(off, bool) or off < 0:
        return None
    try:
        return off if off <= os.path.getsize(path) else None
    except OSError:
        return None


def read_usage(path: str, since: datetime, until: datetime,
               after: Optional[int] = None) -> Dict[str, Dict[str, int]]:
    """{model: {run token field: total}} for the responses whose last line is after byte offset
    `after`, or, with no offset, that ended inside [since, until]."""
    last: Dict[str, Tuple[str, dict, datetime, int]] = {}     # message id -> (model, usage, time, line start)
    pos = 0
    with open(path, "rb") as fh:
        for raw in fh:
            start, pos = pos, pos + len(raw)
            if b'"usage"' not in raw:
                continue
            try:
                rec = json.loads(raw.decode("utf-8", errors="replace"))
            except ValueError:
                continue
            msg = rec.get("message") if isinstance(rec, dict) else None
            if not isinstance(msg, dict) or rec.get("type") != "assistant":
                continue
            usage, mid, model = msg.get("usage"), msg.get("id"), msg.get("model") or ""
            when = parse_time(rec.get("timestamp"))
            if not isinstance(usage, dict) or not mid or not model or model == _SYNTHETIC or when is None:
                continue
            last[mid] = (model, usage, when, start)           # a later line of the response replaces an earlier one
    totals: Dict[str, Dict[str, int]] = {}
    for model, usage, when, start in last.values():
        if not (start >= after if after is not None else since <= when <= until):
            continue
        t = totals.setdefault(model, dict.fromkeys(_FIELDS.values(), 0))
        for src, dst in _FIELDS.items():
            n = usage.get(src)
            if isinstance(n, int) and n > 0:
                t[dst] += n
    return totals


# Codex total_token_usage key -> the run's field. Codex's input_tokens include the cached
# ones; the run's input_tokens, like Claude Code's, do not (see _codex_total).
_CODEX_FIELDS = {"output_tokens": "output_tokens", "cached_input_tokens": "cache_read_tokens",
                 "cache_write_input_tokens": "cache_creation_tokens"}

def _codex_total(usage: Mapping[str, object]) -> Dict[str, int]:
    def n(k: str) -> int:
        v = usage.get(k)
        return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0
    t = {dst: n(src) for src, dst in _CODEX_FIELDS.items()}
    t["input_tokens"] = max(0, n("input_tokens") - n("cached_input_tokens"))
    return t

def read_codex_usage(path: str, since: datetime, until: datetime,
                     after: Optional[int] = None) -> Dict[str, Dict[str, int]]:
    """{model: {run token field: total}}: the growth of Codex's running session total over the
    token_count lines after byte offset `after`, or, with no offset, inside [since, until]."""
    totals: Dict[str, Dict[str, int]] = {}
    model, prev = "", None                                # prev: the running total last seen
    pos = 0
    with open(path, "rb") as fh:
        for raw in fh:
            start, pos = pos, pos + len(raw)
            if b'"turn_context"' not in raw and b'"token_count"' not in raw:
                continue
            try:
                rec = json.loads(raw.decode("utf-8", errors="replace"))
            except ValueError:
                continue
            payload = rec.get("payload") if isinstance(rec, dict) else None
            if not isinstance(payload, dict):
                continue
            if rec.get("type") == "turn_context":
                if isinstance(payload.get("model"), str) and payload["model"]:
                    model = payload["model"]
                continue
            info = payload.get("info") if payload.get("type") == "token_count" else None
            usage = info.get("total_token_usage") if isinstance(info, dict) else None
            if not isinstance(usage, dict):
                continue
            cur = _codex_total(usage)
            when = parse_time(rec.get("timestamp"))
            inside = start >= after if after is not None else (when is not None and since <= when <= until)
            if inside and model:
                base = prev or dict.fromkeys(cur, 0)
                step = {f: max(0, cur[f] - base.get(f, 0)) for f in cur}
                if any(step.values()):
                    t = totals.setdefault(model, dict.fromkeys(_FIELDS.values(), 0))
                    for f, v in step.items():
                        t[f] += v
            prev = cur
    return totals

def subagent_transcripts(path: str) -> List[str]:
    """The sub-agent transcripts of the Claude Code session whose transcript is `path`."""
    base = path[:-len(".jsonl")] if path.endswith(".jsonl") else path
    return sorted(glob.glob(os.path.join(glob.escape(os.path.join(base, "subagents")), "agent-*.jsonl")))


def _add(totals: Dict[str, Dict[str, int]], more: Mapping[str, Mapping[str, int]]) -> None:
    for model, fields in more.items():
        t = totals.setdefault(model, dict.fromkeys(_FIELDS.values(), 0))
        for k, n in fields.items():
            t[k] = t.get(k, 0) + n


def collect(root: str, env: Mapping[str, str], since: Optional[datetime],
            at: Optional[Mapping[str, object]] = None) -> Tuple[Optional[Dict[str, Dict[str, int]]], str, str]:
    """(totals per model, session id, "") or (None, "", why it couldn't be read). The window
    starts at the mark `at` when it fits this transcript, else at the time `since`. For Claude
    Code it also counts the session's sub-agents' responses since `since` (none without it)."""
    started = since
    since = since or datetime.fromtimestamp(0, timezone.utc)
    path = find_transcript(root, env, since)
    codex = agent(env) == "codex"
    if not path:
        return None, "", f"no {'Codex' if codex else 'Claude Code'} transcript found for this session"
    until = datetime.now(timezone.utc)
    try:
        totals = (read_codex_usage if codex else read_usage)(path, since, until, after=_usable(at, path))
    except OSError as e:
        return None, "", f"couldn't read the transcript ({e})"
    if not codex and started is not None:
        for sub in subagent_transcripts(path):
            try:
                _add(totals, read_usage(sub, started, until))
            except OSError:
                continue                                # one unreadable sub-agent file is skipped
    if not totals:
        return None, "", "the transcript has no model turns in this stage's window"
    return totals, _session_id(path), ""


def by_output(totals: Mapping[str, Mapping[str, int]]) -> List[str]:
    """The models, the one that wrote the most output first."""
    return sorted(totals, key=lambda m: (-totals[m]["output_tokens"], m))


def total(totals: Mapping[str, Mapping[str, int]]) -> Dict[str, int]:
    return {f: sum(t[f] for t in totals.values()) for f in _FIELDS.values()}
