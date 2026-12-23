"""
transport.py -- how events reach north (spec Part 3 §3.6, Part 4 §4.4/§4.7) and
the on-disk outbox for when north is unreachable.

Only REST is implemented. `base_url` is the full API base the deployment
provides in BACKEND_API_URL (including any `/sdlc/v1` prefix); the token is
sent as `Authorization: Bearer`. The token never appears in an exception.
"""
from __future__ import annotations

import abc
import http.client
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

SENT, RETRY, DROP = "sent", "retry", "drop"


def sandbox_network_hint(url: str) -> str:
    """A note to add to a connection error when an agent sandbox blocks the network.

    Codex's sandbox, with network access off, points HTTP(S)_PROXY at a dead local
    port (127.0.0.1:9), so every request is refused on this machine and never
    reaches north. Say so, instead of suggesting north is down. Empty otherwise.
    """
    try:
        proxy = urllib.request.getproxies().get(url.split(":", 1)[0].lower(), "")
        if urllib.request.proxy_bypass(urllib.parse.urlsplit(url).hostname or ""):
            return ""
    except Exception:
        return ""
    if not re.match(r"^\w+://(127\.0\.0\.1|localhost):9/?$", proxy or ""):
        return ""
    return (f" -- the agent's sandbox blocks network access (it routes requests to the "
            f"blocking proxy {proxy}), so the request never left this machine. In Codex, "
            f"rerun this helper command outside the sandbox (sandbox_permissions "
            f"\"require_escalated\") and have the user approve it.")


# ---- results and errors ---------------------------------------------------
@dataclass
class SendResult:
    accepted: bool
    duplicate: bool = False
    store_ref: Optional[str] = None
    queued: bool = False          # True: not delivered, parked in the outbox
    event_id: str = ""
    version: Optional[int] = None  # stage.artifact: the version north allocated
    digest: Optional[str] = None   # stage.artifact: the version's digest (the next based_on check uses it)


class TransportError(Exception):
    pass


class TransportUnavailable(TransportError):
    """north unreachable, timed out, or answered 5xx: worth retrying later."""


class Rejected(TransportError):
    """north answered and said no. `code` is the spec error code."""
    code = "rejected"

    def __init__(self, message: str = "", code: Optional[str] = None, status: Optional[int] = None):
        super().__init__(message or (code or self.code))
        if code:
            self.code = code
        self.status = status

    @property
    def reason(self) -> str:
        return self.code


class NotAuthenticated(Rejected):
    code = "not_authenticated"


class ScopeRequired(Rejected):
    """422 scope_required: north needs TENANT_ID and WORKSPACE_ID. Like a 401, the event is
    kept and sent again once they are set, not dropped."""
    code = "scope_required"


class ScopeMismatch(ScopeRequired):
    """403 workspace_mismatch / 403 unknown_tenant / 409 repo_not_registered: TENANT_ID and
    WORKSPACE_ID are set but do not name the repo's tenant and workspace (or the repo is not
    registered there yet). Fixable by configuration, so the event is kept like scope_required."""
    CODES = {403: ("workspace_mismatch", "unknown_tenant"), 409: ("repo_not_registered",)}


class OrderingRejected(Rejected):
    code = "ordering"

    def __init__(self, missing_stage: str = "", message: str = "", status: Optional[int] = 409):
        self.missing_stage = missing_stage
        super().__init__(message or f"earlier stage '{missing_stage}' has no synced version", status=status)


class InputMismatchRejected(Rejected):
    """409 input_mismatch: the stage was not built on the upstream version north holds."""
    code = "input_mismatch"

    def __init__(self, message: str = "", stage: str = "", upstream_stage: str = "",
                 based_on_digest: Optional[str] = None, latest_digest: Optional[str] = None,
                 status: Optional[int] = 409):
        self.stage, self.upstream_stage = stage, upstream_stage
        self.based_on_digest, self.latest_digest = based_on_digest, latest_digest
        super().__init__(message or f"'{stage}' was not built on the latest '{upstream_stage}'", status=status)


class FileTooLargeRejected(Rejected):
    code = "file_too_large"

    def __init__(self, message: str = "", file: str = "", status: Optional[int] = 413):
        self.file = file
        super().__init__(message or f"file '{file}' is over the size limit", status=status)


class HashMismatchRejected(Rejected):
    code = "hash_mismatch"

    def __init__(self, message: str = "", file: str = "", status: Optional[int] = 422):
        self.file = file
        super().__init__(message or f"sha256 of '{file}' does not match its content", status=status)


# ---- interface ------------------------------------------------------------
class Transport(abc.ABC):
    @abc.abstractmethod
    def send(self, event: dict) -> SendResult:
        """Deliver one event. Raises TransportUnavailable or a Rejected subclass."""

    @abc.abstractmethod
    def get_files(self, execution_id: str) -> list:
        """Latest files of every stage: [{stage, version, files:[...]}] (§4.7)."""

    @abc.abstractmethod
    def get_status(self, execution_id: str) -> dict:
        """GET /executions/{id}/status."""

    @abc.abstractmethod
    def get_sync_status(self, execution_id: str) -> dict:
        """GET /executions/{id}/sync-status: per stage ready, out_of_sync (with causes) or missing."""


def _error_info(body: object) -> dict:
    """Flatten the error body shapes we may see ({code,..}, {detail:{code,..}}, {error:{..}})."""
    if not isinstance(body, dict):
        return {}
    for key in ("detail", "error"):
        inner = body.get(key)
        if isinstance(inner, dict):
            merged = dict(body)
            merged.update(inner)
            body = merged
            break
        if isinstance(inner, str) and "message" not in body:
            body = dict(body, message=inner)
    code = body.get("code")
    if not isinstance(code, str) and isinstance(body.get("error"), str):
        code = body["error"]
    out = dict(body)
    out["code"] = code if isinstance(code, str) else ""
    return out


def _message(info: dict, status: int) -> str:
    for k in ("message", "detail", "error"):
        if isinstance(info.get(k), str) and info[k]:
            return info[k]
    return f"HTTP {status}"


class RestTransport(Transport):
    def __init__(self, base_url: str, token: str, timeout: float = 30.0,
                 tenant_id: str = "", workspace_id: str = ""):
        self.base_url = base_url.rstrip("/")
        self._token = token
        self.timeout = timeout
        # Sent on every call (X-Tenant-Id, X-Workspace-Id), each only when set.
        self._scope = {k: v for k, v in (("X-Tenant-Id", tenant_id), ("X-Workspace-Id", workspace_id)) if v}

    def __repr__(self) -> str:
        return f"RestTransport(base_url={self.base_url!r})"

    def set_token(self, token: str) -> None:
        """Replace the bearer token for later requests (/set-api-token)."""
        self._token = token

    # -- http ---------------------------------------------------------------
    def _request(self, method: str, path: str, body: Optional[dict] = None) -> Tuple[int, object]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(self.base_url + path, data=data, method=method, headers={
            # No token (a standalone north without authentication): no Authorization header.
            **({"Authorization": f"Bearer {self._token}"} if self._token else {}),
            **self._scope,
            "Accept": "application/json",
            **({"Content-Type": "application/json"} if data is not None else {}),
        })
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                status, raw = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            raise TransportUnavailable(f"cannot reach north at {self.base_url}: {getattr(e, 'reason', e)}"
                                       f"{sandbox_network_hint(self.base_url)}") from None
        try:
            parsed: object = json.loads(raw.decode("utf-8")) if raw.strip() else {}
        except (ValueError, UnicodeDecodeError):
            parsed = {"message": raw[:200].decode("utf-8", "replace")}
        if 200 <= status < 300:
            return status, parsed
        self._raise_for(status, parsed)
        raise AssertionError("unreachable")

    @staticmethod
    def _raise_for(status: int, parsed: object) -> None:
        info = _error_info(parsed)
        code, msg = info.get("code", ""), _message(info, status)
        if status == 401:
            raise NotAuthenticated(msg, status=status)
        if status == 422 and code == "scope_required":
            raise ScopeRequired(msg, status=status)
        if code in ScopeMismatch.CODES.get(status, ()):
            raise ScopeMismatch(msg, code=code, status=status)
        if status == 409 and code == "ordering":
            missing = info.get("missing_stage") or info.get("stage") or ""
            if not missing:
                m = re.search(r"stage\W+([a-z][a-z-]*)", msg)
                missing = m.group(1) if m else ""
            raise OrderingRejected(str(missing), msg)
        if status == 409 and code == "input_mismatch":
            raise InputMismatchRejected(msg, stage=str(info.get("stage") or ""),
                                        upstream_stage=str(info.get("upstream_stage") or ""),
                                        based_on_digest=info.get("based_on_digest"),
                                        latest_digest=info.get("latest_digest"))
        if status == 413:
            raise FileTooLargeRejected(msg, str(info.get("file") or info.get("path") or ""))
        if status == 422 and code in ("", "hash_mismatch"):
            raise HashMismatchRejected(msg, str(info.get("file") or info.get("path") or ""))
        if status >= 500 or status in (408, 429):
            raise TransportUnavailable(f"north answered HTTP {status}: {msg}")
        raise Rejected(msg, code=code or f"http_{status}", status=status)

    # -- routes -------------------------------------------------------------
    def send(self, event: dict) -> SendResult:
        _, body = self._request("POST", "/events", event)
        b = body if isinstance(body, dict) else {}
        version = b.get("version")
        return SendResult(accepted=bool(b.get("accepted", True)), duplicate=bool(b.get("duplicate", False)),
                          store_ref=b.get("store_ref"), event_id=event.get("event_id", ""),
                          version=version if isinstance(version, int) else None, digest=b.get("digest"))

    def get_files(self, execution_id: str) -> list:
        _, body = self._request("GET", f"/executions/{execution_id}/files")
        if isinstance(body, dict) and isinstance(body.get("stages"), list):
            body = body["stages"]
        if not isinstance(body, list):
            raise TransportUnavailable("north returned an unexpected body for /files")
        return body

    def get_status(self, execution_id: str) -> dict:
        _, body = self._request("GET", f"/executions/{execution_id}/status")
        return body if isinstance(body, dict) else {}

    def get_sync_status(self, execution_id: str) -> dict:
        _, body = self._request("GET", f"/executions/{execution_id}/sync-status")
        return body if isinstance(body, dict) else {}


# ---- outbox ---------------------------------------------------------------
class Outbox:
    """JSONL file of events not yet accepted by north, oldest first, kept in
    `directory` (e.g. <AGENT_CWD>/.majordomo/outbox). Rewrites are atomic;
    events are de-duplicated on event_id."""

    FILENAME = "outbox.jsonl"

    def __init__(self, directory: str):
        self.directory = os.fspath(directory)
        self.path = os.path.join(self.directory, self.FILENAME)

    def pending(self) -> List[dict]:
        out: List[dict] = []
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(ev, dict) and ev.get("event_id"):
                        out.append(ev)
        except OSError:
            pass
        return out

    def _write(self, events: List[dict]) -> None:
        if not events:
            try:
                os.remove(self.path)
            except OSError:
                pass
            return
        os.makedirs(self.directory, exist_ok=True)
        tmp = f"{self.path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for ev in events:
                f.write(json.dumps(ev) + "\n")
        os.replace(tmp, self.path)

    def append(self, event: dict) -> bool:
        """Queue `event`; False if an event with that id is already queued."""
        events = self.pending()
        if any(e["event_id"] == event["event_id"] for e in events):
            return False
        events.append(event)
        self._write(events)
        return True

    def drain(self, send: Callable[[dict], object]) -> Tuple[int, List[Tuple[dict, str]]]:
        """Send pending events oldest first. `send(event)` returns SENT, RETRY
        or DROP (optionally as (verdict, reason)): SENT and DROP remove the
        event, RETRY stops the drain and keeps it and everything after it.
        Returns (events still pending, [(dropped event, reason)])."""
        events = self.pending()
        keep: List[dict] = []
        dropped: List[Tuple[dict, str]] = []
        for i, ev in enumerate(events):
            verdict = send(ev)
            result, reason = verdict if isinstance(verdict, tuple) else (verdict, "")
            if result == RETRY:
                keep = events[i:]
                break
            if result == DROP:
                dropped.append((ev, reason))
        self._write(keep)
        return len(keep), dropped

    def send_or_queue(self, transport: Transport, event: dict) -> SendResult:
        """Send now; if north is unreachable, or needs (correct) TENANT_ID / WORKSPACE_ID, park
        the event and return a SendResult with queued=True. Other rejections still raise."""
        try:
            return transport.send(event)
        except (TransportUnavailable, ScopeRequired):
            self.append(event)
            return SendResult(accepted=False, queued=True, event_id=event.get("event_id", ""))

    def drain_to(self, transport: Transport) -> Tuple[int, List[Tuple[dict, str]]]:
        """Drain through `transport`. Unreachable, unauthenticated, scope-required (or
        mismatched) and ordering answers keep the event (and stop the drain); other rejections
        drop it with the reason, because resending can never succeed."""
        def send(ev: dict):
            try:
                transport.send(ev)
                return SENT
            except (TransportUnavailable, NotAuthenticated, ScopeRequired, OrderingRejected):
                return RETRY
            except Rejected as e:
                return DROP, f"{e.code}: {e}"
        return self.drain(send)
