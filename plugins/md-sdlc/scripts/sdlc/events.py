"""
events.py -- the event envelope, id derivation, file descriptors and the
builders for every event the container sends (spec Part 2 §2.4, §2.5).

The envelope, EVENT_NAMESPACE and stage_event_id are a verbatim mirror of
client/events.py (the two Docker contexts share no code);
tests/test_sdlc_events_contract.py loads both by path and keeps them in step.
"""
from __future__ import annotations

import base64
import hashlib
import mimetypes
import os
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

SCHEMA_VERSION = 1
MODE = "distributed-container"
# Fixed namespace for the UUIDv5 ids of stage events (same value on the
# client side, so a resend from either side derives the same event_id).
EVENT_NAMESPACE = uuid.UUID("6f1c2f0e-5a0b-4d57-9a53-7a2a0f6d3c11")

# Stage order is the ordering rule of §2.5.
STAGES = ("spec", "plan", "ut-cases", "implementation", "unit-test")
# Stage-independent files (the setup report) live in this directory, next to the stages.
SETUP_DIR = "setup"

KIND_ARTIFACT, KIND_REVIEW, KIND_RUBRIC, KIND_SETUP_REPORT = "artifact", "review", "rubric", "setup-report"
FILE_KINDS = (KIND_ARTIFACT, KIND_REVIEW, KIND_RUBRIC, KIND_SETUP_REPORT)

EV_STARTED = "execution.started"
EV_STATUS = "execution.status"
EV_RUN = "stage.run"
EV_ARTIFACT = "stage.artifact"
EV_PULL_REQUEST = "pull_request.opened"

RUN_GENERATE, RUN_REVIEW = "generate", "review"
OUTCOME_COMPLETED, OUTCOME_FAILED = "completed", "failed"
# A run's token counts. input_tokens is only the uncached input; the agent's prompt
# cache reports the rest as tokens written to the cache and tokens read from it.
TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_creation_tokens", "cache_read_tokens")


# ---- envelope and ids (mirror of client/events.py) ------------------------
def stage_event_id(execution_id: str, stage: str, version: int, type_: str, revision: int = 0) -> str:
    """Deterministic event_id for a per-version stage event (the client's mirror
    keeps the same derivation). stage.run and stage.artifact use run_event_id and
    artifact_event_id, because north, not the container, numbers versions."""
    name = f"{execution_id}|{stage}|{version}|{type_}"
    if revision:
        name += f"|r{revision}"
    return str(uuid.uuid5(EVENT_NAMESPACE, name))


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def make_event(type_: str, execution_id: str, payload: dict, *, event_id: Optional[str] = None,
               mode: str = MODE, occurred_at: Optional[str] = None) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "event_id": event_id or str(uuid.uuid4()),
        "type": type_,
        "execution_id": execution_id,
        "mode": mode,
        "occurred_at": occurred_at or now_utc(),
        "payload": payload,
    }


# ---- file descriptors -----------------------------------------------------
class FileTooLarge(Exception):
    """A file is over MAX_INLINE_BYTES. The message names the file."""

    def __init__(self, path: str, size: int, limit: int):
        self.path, self.size, self.limit = path, size, limit
        super().__init__(f"file '{path}' is {size} bytes, over the MAX_INLINE_BYTES limit of {limit}")


class HashMismatch(ValueError):
    """A file descriptor's content does not match its sha256 (or size)."""

    def __init__(self, path: str, detail: str = "sha256 mismatch"):
        self.path = path
        super().__init__(f"file '{path}': {detail}")


_MEDIA_TYPES = {
    ".md": "text/markdown", ".markdown": "text/markdown", ".txt": "text/plain",
    ".json": "application/json", ".jsonl": "application/x-ndjson",
    ".yaml": "application/yaml", ".yml": "application/yaml", ".csv": "text/csv",
    ".html": "text/html", ".log": "text/plain",
}


def media_type_for(path: str, is_text: bool) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in _MEDIA_TYPES:
        return _MEDIA_TYPES[ext]
    guessed = mimetypes.guess_type(path)[0]
    if guessed:
        return guessed
    return "text/plain" if is_text else "application/octet-stream"


def describe_file(root: str, relpath: str, kind: str, max_inline_bytes: int) -> dict:
    """{kind, path, sha256, size, media_type, content} for `root/relpath`.
    `path` is `relpath` with forward slashes (the name the sender gives, §4.7).
    A file that is not valid UTF-8 is carried base64-encoded and the
    descriptor gains `"encoding": "base64"`. Raises FileTooLarge."""
    if kind not in FILE_KINDS:
        raise ValueError(f"unknown file kind {kind!r}")
    rel = relpath.replace("\\", "/")
    full = os.path.join(root, *rel.split("/"))
    size = os.path.getsize(full)
    if max_inline_bytes and size > max_inline_bytes:
        raise FileTooLarge(rel, size, max_inline_bytes)
    with open(full, "rb") as f:
        data = f.read()
    if max_inline_bytes and len(data) > max_inline_bytes:
        raise FileTooLarge(rel, len(data), max_inline_bytes)
    desc = {"kind": kind, "path": rel, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    try:
        content = data.decode("utf-8")
        desc["media_type"] = media_type_for(rel, True)
        desc["content"] = content
    except UnicodeDecodeError:
        desc["media_type"] = media_type_for(rel, False)
        desc["content"] = base64.b64encode(data).decode("ascii")
        desc["encoding"] = "base64"
    return desc


def file_sha256(path: str) -> Optional[str]:
    """sha256 hex of a file on disk, or None if it cannot be read."""
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def artifact_digest(stage: str, review_sha256: str, branch_sha: Optional[str]) -> str:
    """A version's content identity, as north computes it (spec Part 1 §1.7): the
    sha256 of its review file (review.md); for implementation, whose review judges
    code plus a summary, sha256(<review sha256> + "\\n" + <branch_sha>). A review
    run reports it as its `artifact_digest`."""
    if stage == "implementation":
        return hashlib.sha256(f"{review_sha256}\n{branch_sha or ''}".encode("utf-8")).hexdigest()
    return review_sha256


def file_bytes(desc: dict) -> bytes:
    """The raw bytes of a descriptor's content, verified against its sha256 and size."""
    content = desc.get("content", "")
    data = base64.b64decode(content) if desc.get("encoding") == "base64" else content.encode("utf-8")
    path = desc.get("path", "?")
    if hashlib.sha256(data).hexdigest() != desc.get("sha256"):
        raise HashMismatch(path)
    if "size" in desc and desc["size"] != len(data):
        raise HashMismatch(path, f"size mismatch ({desc['size']} != {len(data)})")
    return data


# ---- builders -------------------------------------------------------------
def started_event(execution_id: str, *, repo: str, issue_ref: str, branch: str, target_branch: str,
                  target_sha: Optional[str], branch_sha: Optional[str], agent: str,
                  image_ref: Optional[str] = None, mode: str = MODE) -> dict:
    return make_event(EV_STARTED, execution_id, {
        "repo": repo, "issue_ref": issue_ref, "branch": branch, "target_branch": target_branch,
        "target_sha": target_sha, "branch_sha": branch_sha, "agent": agent, "image_ref": image_ref,
    }, mode=mode)


def status_event(execution_id: str, status: str, error: Optional[str] = None, *, mode: str = MODE) -> dict:
    return make_event(EV_STATUS, execution_id, {"status": status, "error": error}, mode=mode)


def new_run(stage: str, kind: str) -> dict:
    """A run record (spec Part 1 §1.7 "Runs"): one generate or review call, with its
    own run_id. The caller fills in the outcome, model, tokens and session."""
    return {"run_id": str(uuid.uuid4()), "stage": stage, "kind": kind, "outcome": OUTCOME_COMPLETED,
            "model": "", **dict.fromkeys(TOKEN_FIELDS, 0), "session_id": "", "artifact_digest": None,
            "started_at": now_utc()}


def run_event_id(execution_id: str, run_id: str) -> str:
    """Deterministic event_id for stage.run: a run reported twice is a duplicate in north."""
    return str(uuid.uuid5(EVENT_NAMESPACE, f"{execution_id}|run|{run_id}"))


def stage_run_event(execution_id: str, run: dict, *, mode: str = MODE) -> dict:
    """stage.run: one run's model and tokens. Review runs carry the digest of the
    artifact they judged; generate runs carry none."""
    payload: Dict[str, object] = {k: run.get(k) for k in (
        "run_id", "stage", "kind", "outcome", "model", *TOKEN_FIELDS, "session_id", "started_at")}
    if run.get("kind") == RUN_REVIEW and run.get("artifact_digest"):
        payload["artifact_digest"] = run["artifact_digest"]
    return make_event(EV_RUN, execution_id, payload, mode=mode, event_id=run_event_id(execution_id, run["run_id"]))


def artifact_event_id(execution_id: str, stage: str, files: List[dict], run_ids: List[str]) -> str:
    """Deterministic event_id for stage.artifact: the same files and runs synced again
    are a duplicate, and north answers with the version it already allocated."""
    file_set = "\n".join(sorted(f"{f['kind']}\t{f['path']}\t{f['sha256']}" for f in files))
    name = f"{execution_id}|{stage}|{EV_ARTIFACT}|{hashlib.sha256(file_set.encode('utf-8')).hexdigest()}|" \
           + ",".join(sorted(run_ids))
    return str(uuid.uuid5(EVENT_NAMESPACE, name))


def stage_artifact_event(execution_id: str, stage: str, files: List[dict], *, based_on: Dict[str, str],
                         run_ids: List[str], branch_sha: Optional[str], target_sha: Optional[str] = None,
                         score: Optional[float] = None, rubric_version: Optional[str] = None,
                         session_id: str = "", mode: str = MODE) -> dict:
    """stage.artifact, the one event that creates a version in north (§4.4). It
    carries no version number: north allocates it and answers with it and the digest."""
    payload: Dict[str, object] = {
        "stage": stage, "files": files, "based_on": dict(based_on), "run_ids": list(run_ids),
        "branch_sha": branch_sha, "score": score, "rubric_version": rubric_version, "session_id": session_id,
    }
    if target_sha:
        payload["target_sha"] = target_sha
    return make_event(EV_ARTIFACT, execution_id, payload, mode=mode,
                      event_id=artifact_event_id(execution_id, stage, files, run_ids))


def pull_request_event_id(execution_id: str, url: str) -> str:
    """Deterministic event_id for pull_request.opened: the same PR synced again is a duplicate in north."""
    return str(uuid.uuid5(EVENT_NAMESPACE, f"{execution_id}|pull_request|{url}"))


def pull_request_event(execution_id: str, url: str, *, branch: str, target_branch: str,
                       mode: str = MODE) -> dict:
    return make_event(EV_PULL_REQUEST, execution_id, {
        "pull_request_url": url, "branch": branch, "target_branch": target_branch,
    }, mode=mode, event_id=pull_request_event_id(execution_id, url))
