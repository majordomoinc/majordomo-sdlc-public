"""
provider.py -- which git host a repo URL is on, and how REPO_TOKEN authenticates to it.

GitHub: a token, sent as `Authorization: token <t>`; git username `x-access-token`.
Bitbucket Cloud: either a repository/workspace access token (no ":"), sent as a Bearer token, git
username `x-token-auth`; or an app password written `username:app_password`, sent as Basic auth, and
the same pair answers git's prompts.
"""
from __future__ import annotations

import base64
import re
from typing import Optional, Tuple

GITHUB, BITBUCKET = "github", "bitbucket"

_REPO_RES = (
    (GITHUB, re.compile(r"github\.com[:/]+([^/]+)/([^/.]+?)(?:\.git)?/?$")),
    (BITBUCKET, re.compile(r"bitbucket\.org[:/]+([^/]+)/([^/.]+?)(?:\.git)?/?$")),
)


def parse_repo(repo_url: str) -> Optional[Tuple[str, str, str]]:
    """(provider, owner, repo) for a GitHub or Bitbucket Cloud URL (https, ssh or scp-like), else None."""
    url = (repo_url or "").strip()
    for provider, rx in _REPO_RES:
        m = rx.search(url)
        if m:
            return provider, m.group(1), m.group(2)
    return None


def bitbucket_auth_header(token: str) -> Optional[str]:
    """Authorization header value for the Bitbucket API from REPO_TOKEN, or None when it is empty."""
    token = (token or "").strip()
    if not token:
        return None
    if ":" in token:                                   # username:app_password
        return "Basic " + base64.b64encode(token.encode("utf-8")).decode("ascii")
    return f"Bearer {token}"
