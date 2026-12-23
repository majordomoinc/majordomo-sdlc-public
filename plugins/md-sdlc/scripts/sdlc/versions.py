"""
versions.py -- the local version store (plan C2).

State lives in `<AGENT_CWD>/.majordomo/execution/<execution-id>/state.json`
(atomic writes), next to the stage files `<stage>/...` and `setup/...`.
Only version metadata is kept per version; the files on disk are the latest
run's, because a stage re-run reuses the artifact in place. Old versions are
never fetched from north and never kept.

Local version numbers are allocated per stage and only go up; they are the
container's own counter. North numbers the versions it stores (`north_version`,
returned by /sync), and each stage remembers the digest of the latest version
north holds (`north_digest`) for the next `based_on` check.

Each version keeps the runs that produced it (`runs`: the generate run, then
one run per /review). /sync names them in `run_ids`.
"""
from __future__ import annotations

import copy
import json
import os
import threading
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .events import (OUTCOME_COMPLETED, RUN_GENERATE, RUN_REVIEW, SETUP_DIR, STAGES, KIND_RUBRIC,
                     KIND_SETUP_REPORT, TOKEN_FIELDS, file_bytes)

SCHEMA = 1

_META_FIELDS = ("model", *TOKEN_FIELDS, "session_id", "transcript", "branch_sha",
                "target_sha", "target_branch", "score", "rubric_version", "files", "based_on", "runs")


class StateError(Exception):
    pass


class RestoreError(ValueError):
    """A restore payload failed verification; nothing was written."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _check_stage(stage: str) -> None:
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage!r} (expected one of {', '.join(STAGES)})")


def split_version_path(relpath: str):
    """('<stage>' or 'setup', rest) for a path relative to the execution dir,
    or ('', path) when it has no such leading directory. The descriptor path
    sent to north is `rest` (the name inside the stage's store directory)."""
    rel = relpath.replace("\\", "/").lstrip("/")
    parts = rel.split("/")
    if len(parts) > 1 and (parts[0] in STAGES or parts[0] == SETUP_DIR):
        return parts[0], "/".join(parts[1:])
    return "", rel


def _safe_rel(path: str) -> str:
    rel = path.replace("\\", "/")
    parts = rel.split("/")
    if not rel or rel.startswith("/") or ":" in parts[0] or any(p in ("", ".", "..") for p in parts):
        raise RestoreError(f"unsafe file path in restore payload: {path!r}")
    return rel


def _atomic_write(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


class VersionStore:
    def __init__(self, execution_dir: str):
        self.dir = os.fspath(execution_dir)
        self.state_path = os.path.join(self.dir, "state.json")
        self._lock = threading.RLock()
        self._state = self._load()

    # -- persistence --------------------------------------------------------
    def _load(self) -> dict:
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                state = json.load(f)
        except FileNotFoundError:
            return {"schema": SCHEMA, "last_stage": None, "stages": {}}
        except (OSError, ValueError) as e:
            raise StateError(f"cannot read {self.state_path}: {e}") from None
        if not isinstance(state, dict) or not isinstance(state.get("stages"), dict):
            raise StateError(f"{self.state_path} is not a version-store state file")
        state.setdefault("last_stage", None)
        return state

    def _save(self) -> None:
        _atomic_write(self.state_path, json.dumps(self._state, indent=2, sort_keys=True).encode("utf-8"))

    def _stage(self, stage: str) -> dict:
        _check_stage(stage)
        return self._state["stages"].setdefault(stage, {"next_version": 1, "versions": []})

    def _find(self, stage: str, version: Optional[int]) -> dict:
        versions = self._stage(stage)["versions"]
        if not versions:
            raise KeyError(f"no local version of stage '{stage}'")
        if version is None:
            return max(versions, key=lambda v: v["version"])
        for v in versions:
            if v["version"] == version:
                return v
        raise KeyError(f"no version {version} of stage '{stage}'")

    # -- paths --------------------------------------------------------------
    def stage_dir(self, stage: str) -> str:
        _check_stage(stage)
        return os.path.join(self.dir, stage)

    def abs_path(self, relpath: str) -> str:
        return os.path.join(self.dir, *relpath.replace("\\", "/").split("/"))

    # -- queries ------------------------------------------------------------
    def latest(self, stage: str) -> Optional[dict]:
        with self._lock:
            versions = self._stage(stage)["versions"]
            if not versions:
                return None
            return copy.deepcopy(max(versions, key=lambda v: v["version"]))

    def versions(self, stage: str) -> List[dict]:
        with self._lock:
            return copy.deepcopy(sorted(self._stage(stage)["versions"], key=lambda v: v["version"]))

    def last_stage(self) -> Optional[str]:
        """The stage most recently run or reviewed (the default for /review)."""
        return self._state.get("last_stage")

    def ever_synced(self, stage: str) -> bool:
        """True if any version of the stage reached north, including versions
        restored from north. Stays true when a later /review makes that version
        unsynced again (north still has it)."""
        with self._lock:
            return any(v.get("ever_synced") for v in self._stage(stage)["versions"])

    @staticmethod
    def is_reviewed(v: dict) -> bool:
        """True once a /review succeeded on this version (it attached the rubric and
        recorded a review run). Only reviewed versions may be synced."""
        return (any(f.get("kind") == KIND_RUBRIC for f in v.get("files") or [])
                and VersionStore.last_review_run(v) is not None)

    @staticmethod
    def last_review_run(v: dict) -> Optional[dict]:
        """The latest completed review run of a version, or None."""
        reviews = [r for r in v.get("runs") or []
                   if r.get("kind") == RUN_REVIEW and r.get("outcome") == OUTCOME_COMPLETED and r.get("artifact_digest")]
        return reviews[-1] if reviews else None

    @staticmethod
    def sync_run_ids(v: dict) -> List[str]:
        """The runs a /sync puts into the version: its generate run(s) and its latest
        review. Earlier reviews of the same version stay unsynced in north."""
        ids = [r["run_id"] for r in v.get("runs") or [] if r.get("kind") == RUN_GENERATE]
        review = VersionStore.last_review_run(v)
        if review is not None:
            ids.append(review["run_id"])
        return ids

    def north_digest(self, stage: str) -> Optional[str]:
        """Digest of the latest version of `stage` north holds, as last seen (sync or restore)."""
        with self._lock:
            return self._stage(stage).get("north_digest")

    def north_digests(self) -> Dict[str, str]:
        with self._lock:
            return {s: st["north_digest"] for s, st in self._state["stages"].items() if st.get("north_digest")}

    def unsynced_stages(self) -> List[str]:
        """Stages whose latest local version is not synced, in stage order."""
        with self._lock:
            out = []
            for stage in STAGES:
                versions = self._state["stages"].get(stage, {}).get("versions", [])
                if versions and not max(versions, key=lambda v: v["version"])["synced"]:
                    out.append(stage)
            return out

    # -- mutations ----------------------------------------------------------
    def allocate(self, stage: str, **meta) -> dict:
        """A new local version for a stage run. Numbers only go up, also across restores."""
        unknown = set(meta) - set(_META_FIELDS)
        if unknown:
            raise ValueError(f"unknown version field(s): {', '.join(sorted(unknown))}")
        with self._lock:
            st = self._stage(stage)
            version = max([st["next_version"]] + [v["version"] + 1 for v in st["versions"]])
            rec = {
                "version": version, "model": "", **dict.fromkeys(TOKEN_FIELDS, 0),
                "session_id": "", "transcript": None, "branch_sha": None, "target_sha": None,
                "target_branch": None, "score": None, "rubric_version": None, "files": [],
                "based_on": {}, "runs": [], "revision": 0, "synced": False, "ever_synced": False,
                "store_ref": None, "north_version": None, "digest": None, "created_at": _now(),
            }
            rec.update(copy.deepcopy(meta))
            st["versions"].append(rec)
            st["next_version"] = version + 1
            self._state["last_stage"] = stage
            self._save()
            return copy.deepcopy(rec)

    def bump_revision(self, stage: str) -> int:
        """What /review does: the latest version's review changes, so it is
        unsynced again (its next /sync names the new review run)."""
        with self._lock:
            v = self._find(stage, None)
            v["revision"] += 1
            v["synced"] = False
            self._state["last_stage"] = stage
            self._save()
            return v["revision"]

    def set_review_result(self, stage: str, *, score: Optional[float], rubric_version: Optional[str],
                          files: Optional[List[dict]] = None, run: Optional[dict] = None,
                          version: Optional[int] = None) -> dict:
        """Record the review outcome on a version (default: the latest). `files`
        (review/rubric entries) are merged by path; `run` (the review run, with
        its own model and tokens) is appended to the version's runs. A version
        that was already synced becomes unsynced again."""
        with self._lock:
            v = self._find(stage, version)
            if v["synced"]:
                v["revision"] += 1
                v["synced"] = False
            v["score"], v["rubric_version"] = score, rubric_version
            if run is not None:
                v.setdefault("runs", []).append(dict(run))
            if files:
                by_path = {f["path"]: f for f in v["files"]}
                for f in files:
                    by_path[f["path"]] = dict(f)
                v["files"] = list(by_path.values())
            self._save()
            return copy.deepcopy(v)

    def mark_synced(self, stage: str, version: int, store_ref: Optional[str],
                    north_version: Optional[int] = None, digest: Optional[str] = None) -> None:
        """North accepted the version: it now holds it as `north_version` with `digest`."""
        with self._lock:
            v = self._find(stage, version)
            v["synced"], v["ever_synced"], v["store_ref"] = True, True, store_ref
            if north_version is not None:
                v["north_version"] = north_version
            if digest:
                v["digest"] = digest
                self._stage(stage)["north_digest"] = digest
            self._save()

    # -- restore ------------------------------------------------------------
    def restore(self, files_payload: List[dict]) -> List[dict]:
        """Apply `GET /executions/{id}/files`: `[{stage, version, files:[{kind,
        path, sha256, size, media_type, content}]}]`.

        Every file's sha256 and size is verified BEFORE anything is written
        (RestoreError otherwise). A stage already holding a local version >=
        the restored one is left alone (never downgrade). Otherwise the files
        go under `<dir>/<stage>/` (setup reports under `<dir>/setup/`) and the
        version is recorded as synced with north's version number."""
        with self._lock:
            plan = []
            for entry in files_payload or []:
                stage, version = entry.get("stage"), entry.get("version")
                if stage not in STAGES:
                    raise RestoreError(f"unknown stage {stage!r} in restore payload")
                if not isinstance(version, int) or version < 1:
                    raise RestoreError(f"bad version {version!r} for stage '{stage}' in restore payload")
                items = []
                for desc in entry.get("files") or []:
                    rel = _safe_rel(desc.get("path", ""))
                    try:
                        data = file_bytes(desc)
                    except ValueError as e:
                        raise RestoreError(f"restore of {stage} v{version} rejected: {e}") from None
                    top = SETUP_DIR if desc.get("kind") == KIND_SETUP_REPORT else stage
                    items.append((desc, f"{top}/{rel}", data))
                digest = entry.get("digest")
                plan.append((stage, version, digest if isinstance(digest, str) and digest else None, items))

            results = []
            for stage, version, digest, items in plan:
                if digest:  # what north holds, whether or not the local copy is kept
                    self._stage(stage)["north_digest"] = digest
                versions = self._stage(stage)["versions"]
                newest = max((v["version"] for v in versions), default=0)
                if newest >= version:
                    results.append({"stage": stage, "version": version, "restored": False,
                                    "reason": "local_newer" if newest > version else "already_local"})
                    continue
                files = []
                for desc, relpath, data in items:
                    _atomic_write(self.abs_path(relpath), data)
                    files.append({"kind": desc.get("kind"), "path": relpath, "sha256": desc.get("sha256"),
                                  "size": desc.get("size"), "media_type": desc.get("media_type")})
                versions.append({
                    "version": version, "model": "", **dict.fromkeys(TOKEN_FIELDS, 0),
                    "session_id": "", "transcript": None, "branch_sha": None, "target_sha": None,
                    "target_branch": None, "score": None, "rubric_version": None, "files": files,
                    "based_on": {}, "runs": [], "revision": 0, "synced": True, "ever_synced": True,
                    "store_ref": None, "north_version": version, "digest": digest,
                    "created_at": _now(), "restored": True,
                })
                st = self._stage(stage)
                st["next_version"] = max(st["next_version"], version + 1)
                results.append({"stage": stage, "version": version, "restored": True, "reason": None})
            self._save()
            return results
