"""
mdlogin.py -- sign in to north with the git provider, for Direct-User (spec Part 2 §2.2,
§2.6 "login script"). A stdlib port of node-cli/src/login.js and the credential
file of node-cli/src/creds.js, so a login from either tool works for both.

North does the provider side and answers with its own session token; the
provider's token never reaches this machine. Two flows:
  browser -- PKCE, with a one-shot listener on 127.0.0.1 that north redirects
             the browser to with a one-time code. In one step, or in two
             (--start prints the link and exits; --wait opens the browser and
             waits) so an agent that shows output only when a command ends can
             show the link before the browser opens;
  device  -- for a machine with no browser (ssh): the user enters a code on
             another device while this side polls north. It is split in two
             steps (start, then --wait) so the code can be shown before polling.

The session is stored in ~/.majordomo/credentials.json ($MAJORDOMO_CREDENTIALS, or
$MAJORDOMO_HOME/credentials.json):
{token, expires_at, user, api_url}. The token is never printed.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from typing import Callable, Dict, Mapping, Optional, Tuple

# Commands are slash commands in Claude Code (/md-sdlc:login) and skill mentions in Codex
# ($md-sdlc:login); Codex sets CODEX_THREAD_ID for the commands it runs (see usage.agent).
IN_CODEX = bool((os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID") or "").strip())
CMD = "$md-sdlc:" if IN_CODEX else "/md-sdlc:"
AGENT_LABEL = "Codex" if IN_CODEX else "Claude Code"

PROVIDERS = ("github", "bitbucket")
DEFAULT_TIMEOUT_S = 5 * 60
DEVICE_FILE = "device-login.json"
BROWSER_FILE = "browser-login.json"
LINK_LABEL = "Sign-in link (single-use, valid for 5 minutes):"
# North's answer (422 scope_required) to a call without X-Tenant-Id / X-Workspace-Id.
SCOPE_HINT = ("Majordomo needs TENANT_ID and WORKSPACE_ID (the repo's tenant and workspace) -- "
              "set them in your environment, ./.env or ~/.majordomo/.env")

LOOPBACK_ERRORS = {
    "access_denied": "sign-in was declined at the provider",
    "provider_unavailable": "the git provider could not be reached, or refused the sign-in",
    "auth_code_invalid": f"the provider rejected the sign-in code -- run {CMD}login again",
}

_REMOTE_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*://)?(?:[^@/]+@)?([^/:]+)", re.IGNORECASE)


class LoginError(Exception):
    """A sign-in problem, safe to show as-is."""


# ---- the credential file (creds.js) ---------------------------------------------------
def majordomo_home(env: Mapping[str, str]) -> str:
    """The folder holding .env and credentials.json: $MAJORDOMO_HOME, else ~/.majordomo (as the node CLI)."""
    return env.get("MAJORDOMO_HOME") or os.path.join(os.path.expanduser("~"), ".majordomo")


def credentials_path(env: Mapping[str, str]) -> str:
    return env.get("MAJORDOMO_CREDENTIALS") or os.path.join(majordomo_home(env), "credentials.json")


def load_credentials(env: Mapping[str, str]) -> Optional[dict]:
    try:
        with open(credentials_path(env), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("token") else None


def _write_private(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass                                            # not supported on this OS
    os.replace(tmp, path)


def save_credentials(env: Mapping[str, str], token: str, expires_at: Optional[str], user: Optional[dict],
                     api_url: str) -> str:
    path = credentials_path(env)
    _write_private(path, {"token": token, "expires_at": expires_at, "user": user, "api_url": api_url})
    return path


def clear_credentials(env: Mapping[str, str]) -> bool:
    try:
        os.remove(credentials_path(env))
        return True
    except OSError:
        return False


def device_path(env: Mapping[str, str]) -> str:
    return os.path.join(os.path.dirname(credentials_path(env)), DEVICE_FILE)


def browser_path(env: Mapping[str, str]) -> str:
    return os.path.join(os.path.dirname(credentials_path(env)), BROWSER_FILE)


# ---- PKCE, provider, browser ------------------------------------------------------------
def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def challenge_of(verifier: str) -> str:
    return _b64url(hashlib.sha256(verifier.encode("ascii")).digest())


def pkce_pair() -> Tuple[str, str]:
    """(verifier, challenge) per RFC 7636, S256."""
    verifier = _b64url(secrets.token_bytes(32))
    return verifier, challenge_of(verifier)


def provider_from_remote(remote: str) -> str:
    """github or bitbucket from a git remote URL (https, ssh or scp-like)."""
    m = _REMOTE_RE.match(str(remote))
    host = (m.group(1) if m else "").lower()
    if "github" in host:
        return "github"
    if host == "bitbucket.org":
        return "bitbucket"
    raise LoginError(f"unsupported git host {host or remote} -- use --provider github|bitbucket")


def detect_provider(cwd: Optional[str]) -> Optional[str]:
    """The provider of the origin remote of the repo at cwd; None outside a repo."""
    if not cwd:
        return None
    try:
        r = subprocess.run(["git", "remote", "get-url", "origin"], cwd=cwd, capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    remote = r.stdout.strip() if r.returncode == 0 else ""
    return provider_from_remote(remote) if remote else None


def can_open_browser(env: Mapping[str, str], platform: str = sys.platform) -> bool:
    """False where a browser can't be opened: MAJORDOMO_NO_BROWSER, ssh, Linux without a display."""
    if env.get("MAJORDOMO_NO_BROWSER") or env.get("SSH_CONNECTION") or env.get("SSH_TTY"):
        return False
    if platform.startswith("linux") and not env.get("DISPLAY") and not env.get("WAYLAND_DISPLAY"):
        return False
    return True


class Browser:
    """Opens a URL in the user's browser; tests replace `open`."""
    open: Callable[[str], bool] = staticmethod(webbrowser.open)


browser = Browser()


# ---- the loopback listener --------------------------------------------------------------
def _page(title: str, text: str) -> bytes:
    return (f'<!doctype html><meta charset="utf-8"><title>{title}</title>'
            f'<body style="font-family:system-ui,sans-serif;max-width:32rem;margin:4rem auto"><h1>{title}</h1>'
            f"<p>{text}</p></body>").encode("utf-8")


class Loopback:
    """A one-shot listener on 127.0.0.1 (random port) for north's redirect. `wait()`
    returns the one-time code, or raises on an error redirect or a timeout. A
    request without our state is answered 400 and ignored."""

    def __init__(self, state: str, port: int = 0):
        self.state = state
        self.code: Optional[str] = None
        self.error: Optional[str] = None
        self._done = threading.Event()
        loop = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):               # quiet
                pass

            def _answer(self, status: int, title: str, text: str) -> None:
                body = _page(title, text)
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                if u.path != "/callback":
                    self.send_response(404)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                q = urllib.parse.parse_qs(u.query)
                one = lambda k: (q.get(k) or [""])[0]   # noqa: E731
                if loop._done.is_set() or one("state") != loop.state:
                    return self._answer(400, "Sign-in failed",
                                        f"This sign-in does not belong to a running {CMD}login. Run it again.")
                if one("error"):
                    self._answer(400, "Sign-in failed", "Return to the terminal for details.")
                    loop.error = LOOPBACK_ERRORS.get(one("error"), f"sign-in failed: {one('error')}")
                    loop._done.set()
                    return
                if not one("code"):
                    return self._answer(400, "Sign-in failed", f"No sign-in code was received. Run {CMD}login again.")
                self._answer(200, "Signed in",
                             f"You are signed in to Majordomo. You can close this tab and return to {AGENT_LABEL}.")
                loop.code = one("code")
                loop._done.set()

        try:
            self._server = http.server.HTTPServer(("127.0.0.1", port), Handler)
        except OSError as e:
            raise LoginError(f"could not listen on 127.0.0.1:{port} for the sign-in ({e}) -- run {CMD}login again") from None
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        self._thread.start()

    def wait(self, timeout_s: float) -> str:
        try:
            if not self._done.wait(timeout_s):
                raise LoginError(f"timed out waiting for the browser sign-in -- try {CMD}login --device")
        finally:
            self.close()
        if self.error:
            raise LoginError(self.error)
        return self.code or ""

    def close(self) -> None:
        if self._thread.is_alive():
            self._server.shutdown()
        self._server.server_close()


# ---- north's sign-in routes -------------------------------------------------------------
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None                                     # the 3xx comes back as an HTTPError


def call(api_url: str, method: str, route: str, body: Optional[dict] = None, *, token: str = "",
         follow_redirects: bool = True, scope: Optional[Mapping[str, str]] = None
         ) -> Tuple[int, object, Mapping[str, str]]:
    """One request with no bearer unless `token`, and `scope` (X-Tenant-Id / X-Workspace-Id)
    as extra headers. (status, parsed JSON or None, headers) for any HTTP answer; LoginError
    only when north can't be reached."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json", **(scope or {})}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(api_url + route, data=data, method=method, headers=headers)
    opener = urllib.request.build_opener() if follow_redirects else urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=15) as resp:
            status, raw, hdrs = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e:
        status, raw, hdrs = e.code, e.read(), e.headers
    except (urllib.error.URLError, OSError) as e:
        from sdlc.transport import sandbox_network_hint  # same scripts folder
        raise LoginError(f"Majordomo unreachable at {api_url} -- {getattr(e, 'reason', e)}"
                         f"{sandbox_network_hint(api_url)}") from None
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw and raw.strip() else None
    except (ValueError, UnicodeDecodeError):
        parsed = None
    return status, parsed, hdrs


def refused(status: int, data: object) -> LoginError:
    if status == 404:
        return LoginError("Majordomo has no sign-in route (HTTP 404) -- is sign-in enabled on the Majordomo server, "
                          "and BACKEND_API_URL the API base?")
    info = data if isinstance(data, dict) else {}
    if isinstance(info.get("detail"), dict):           # {detail: {code, message}}, as node-cli also reads it
        info = info["detail"]
    if status == 422 and info.get("code") == "scope_required":
        return LoginError(f"{SCOPE_HINT} (HTTP 422)")
    msg = str(info.get("message") or info.get("code") or "")
    if status == 422 and "not configured" in msg and "provider" in msg:
        other = next((p for p in PROVIDERS if f'"{p}"' not in msg), "github")
        msg += f" -- this Majordomo server does not sign in with that provider: use --provider {other}"
    return LoginError(f"{msg} (HTTP {status})" if msg else f"Majordomo answered HTTP {status}")


def session(data: object) -> Dict[str, object]:
    if not isinstance(data, dict) or not data.get("token"):
        raise LoginError("Majordomo returned no token")
    return {"token": data["token"], "expires_at": data.get("expires_at"), "user": data.get("user")}


def browser_login(api_url: str, provider: str, timeout_s: float, say: Callable[[str], object],
                  scope: Optional[Mapping[str, str]] = None) -> Dict[str, object]:
    """`scope` (X-Tenant-Id / X-Workspace-Id) goes on both calls: the sign-in is for them."""
    verifier, challenge = pkce_pair()
    state = _b64url(secrets.token_bytes(16))
    lb = Loopback(state)
    try:
        q = urllib.parse.urlencode({"provider": provider, "code_challenge": challenge, "code_challenge_method": "S256",
                                    "redirect_port": str(lb.port), "state": state})
        # Ask north first (no redirect following) so a refusal shows here, not in
        # the browser; then send the browser straight to the provider.
        status, data, headers = call(api_url, "GET", f"/auth/login/start?{q}", follow_redirects=False, scope=scope)
        to = headers.get("Location") if headers else None
        if not (300 <= status < 400) or not to:
            raise refused(status, data)
        # The link is always printed first, whatever happens next: the browser may not
        # open, may open on another machine, or the sign-in may fail or time out.
        say(f"{LINK_LABEL}\n  {to}")
        open_browser(to, say)
        code = lb.wait(timeout_s)
    finally:
        lb.close()
    return exchange(api_url, code, verifier, scope)


def open_browser(url: str, say: Callable[[str], object]) -> None:
    say("Opening your browser to sign in...")
    try:
        opened = browser.open(url)
    except Exception:                                   # webbrowser can raise on odd setups
        opened = False
    if not opened:
        say(f"Could not open a browser -- open the sign-in link in any browser on this machine:\n  {url}")


def exchange(api_url: str, code: str, verifier: str, scope: Optional[Mapping[str, str]]) -> Dict[str, object]:
    status, data, _ = call(api_url, "POST", "/auth/token", {"code": code, "code_verifier": verifier}, scope=scope)
    if status != 200:
        raise refused(status, data)
    return session(data)


def _free_port() -> int:
    """A port free on 127.0.0.1 now, for browser_wait's listener to take a moment later."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def browser_start(env: Mapping[str, str], api_url: str, provider: str, timeout_s: float,
                  say: Callable[[str], object], now: Callable[[], float] = time.time,
                  scope: Optional[Mapping[str, str]] = None) -> dict:
    """Step 1 of the two-step browser flow: get the sign-in link from north, print it and exit
    -- no browser yet, no waiting -- so an agent that shows a command's output only when it
    ends (Codex) can show the link first. What step 2 needs goes in browser-login.json
    (private, like device-login.json; removed when step 2 ends)."""
    verifier, challenge = pkce_pair()
    state = _b64url(secrets.token_bytes(16))
    port = _free_port()
    q = urllib.parse.urlencode({"provider": provider, "code_challenge": challenge, "code_challenge_method": "S256",
                                "redirect_port": str(port), "state": state})
    status, data, headers = call(api_url, "GET", f"/auth/login/start?{q}", follow_redirects=False, scope=scope)
    to = headers.get("Location") if headers else None
    if not (300 <= status < 400) or not to:
        raise refused(status, data)
    pending = {"state": state, "verifier": verifier, "port": port, "link": to, "api_url": api_url,
               "deadline": now() + timeout_s, "scope": dict(scope or {})}
    _write_private(browser_path(env), pending)
    say(f"{LINK_LABEL}\n  {to}")
    return pending


def browser_wait(env: Mapping[str, str], say: Callable[[str], object],
                 now: Callable[[], float] = time.time) -> Tuple[Dict[str, object], str]:
    """Step 2: listen for north's redirect, open the browser at the link step 1 printed, and
    wait until the sign-in is over. (session, api_url)."""
    path = browser_path(env)
    try:
        with open(path, "r", encoding="utf-8") as f:
            pending = json.load(f)
    except (OSError, ValueError):
        raise LoginError(f"no browser sign-in is in progress -- run {CMD}login again.") from None
    try:
        left = float(pending.get("deadline") or 0) - now()
        if left <= 0:
            raise LoginError(f"the sign-in link expired -- run {CMD}login again")
        lb = Loopback(str(pending["state"]), int(pending["port"]))
        try:
            # Print the link again, first: when this runs in the background its output is only
            # shown once it exits, so the agent reads this output while it waits and relays the link.
            say(f"{LINK_LABEL}\n  {pending['link']}")
            open_browser(str(pending["link"]), say)
            say("Waiting for you to finish signing in...")
            code = lb.wait(left)
        finally:
            lb.close()
        return exchange(pending["api_url"], code, pending["verifier"], pending.get("scope")), pending["api_url"]
    finally:
        try:
            os.remove(path)                             # single-use: signed in, refused or timed out
        except OSError:
            pass


def device_start(env: Mapping[str, str], api_url: str, provider: str, say: Callable[[str], object],
                 now: Callable[[], float] = time.time, scope: Optional[Mapping[str, str]] = None) -> dict:
    """Step 1 of the device flow: show the code, keep what step 2 needs in device-login.json
    (`scope` too: north takes the poll only from the tenant and workspace the sign-in started in)."""
    status, data, _ = call(api_url, "POST", "/auth/device/start", {"provider": provider}, scope=scope)
    if status != 200 or not isinstance(data, dict) or not data.get("device_code"):
        raise refused(status, data)
    pending = {"device_code": data["device_code"], "interval": float(data.get("interval") or 5),
               "deadline": now() + float(data.get("expires_in") or 900), "api_url": api_url, "provider": provider,
               "scope": dict(scope or {})}
    _write_private(device_path(env), pending)
    say(f"To sign in, open {data.get('verification_uri')} and enter the code: {data.get('user_code')}")
    return pending


def device_wait(env: Mapping[str, str], say: Callable[[str], object], sleep: Callable[[float], object] = time.sleep,
                now: Callable[[], float] = time.time) -> Tuple[Dict[str, object], str]:
    """Step 2: poll north until the user has entered the code. (session, api_url)."""
    path = device_path(env)
    try:
        with open(path, "r", encoding="utf-8") as f:
            pending = json.load(f)
    except (OSError, ValueError):
        raise LoginError(f"no device sign-in is in progress -- run {CMD}login --device first.") from None
    say("Waiting for you to finish signing in...")
    interval = float(pending.get("interval") or 5)

    def done() -> None:                                 # signed in, refused or expired; not on a network hiccup
        try:
            os.remove(path)
        except OSError:
            pass

    while now() < float(pending.get("deadline") or 0):
        sleep(interval)
        status, data, _ = call(pending["api_url"], "POST", "/auth/device/poll", {"device_code": pending["device_code"]},
                               scope=pending.get("scope"))
        if status == 200:
            done()
            return session(data), pending["api_url"]
        if status != 202:
            done()
            raise refused(status, data)
        if isinstance(data, dict) and data.get("interval") is not None:
            interval = float(data["interval"])
    done()
    raise LoginError(f"the device code expired -- run {CMD}login --device again")


def logout(env: Mapping[str, str], api_url: str, token: str, scope: Optional[Mapping[str, str]] = None) -> bool:
    """Sign out in north (an expired token is sent too). True if north confirmed. North records
    the sign-out; the token itself stays valid until it expires, so the caller deletes it here."""
    try:
        status, _, _ = call(api_url, "POST", "/auth/logout", token=token, scope=scope)
    except LoginError:
        return False
    return 200 <= status < 300
