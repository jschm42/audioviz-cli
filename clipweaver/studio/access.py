"""Access to a studio that others could reach: a token to sign in, then a session in a cookie."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fastapi.responses import JSONResponse, RedirectResponse, Response

from clipweaver.config import ConfigError

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi import Request

# Browsers send a cookie to every port of a host, so on 127.0.0.1 all other local programs
# would get it. Browsers resolve names below .localhost to this computer by themselves.
STUDIO_HOST = "clipweaver.localhost"
TOKEN_FILE = "studio-token"
SESSION_COOKIE = "clipweaver_session"
# Browsers accept this prefix only over HTTPS and only from the host itself.
PUBLIC_COOKIE = "__Host-clipweaver_session"
# Held the token itself on 127.0.0.1 in earlier versions.
OLD_COOKIE = "clipweaver_token"
SESSION_SECONDS = 30 * 24 * 3600


def public_host(url: str) -> str:
    """The Host header that browsers send for the address of the reverse proxy."""
    parts = urlsplit(url.strip().lower())
    try:
        port = parts.port
    except ValueError:
        port = 0
    is_plain = parts.scheme == "https" and parts.path in ("", "/")
    if not is_plain or not parts.hostname or parts.username or parts.query or port == 0:
        raise ConfigError(f"The public address must look like https://name:8443, not {url}")
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    return host if port in (None, 443) else f"{host}:{port}"


def access_token(folder: Path) -> str:
    """The key for a studio that others could reach. Kept, so that it survives a restart."""
    path = folder / TOKEN_FILE
    if path.exists() and (token := path.read_text(encoding="utf-8").strip()):
        return token
    token = secrets.token_urlsafe(32)
    path.touch(mode=0o600)
    path.write_text(token, encoding="utf-8")
    return token


def _same(first: str, second: str) -> bool:
    return secrets.compare_digest(first.encode(), second.encode())


def _signature(token: str, content: str) -> str:
    return hmac.new(token.encode(), f"session.{content}".encode(), hashlib.sha256).hexdigest()


def new_session(token: str) -> str:
    """A pass that expires and does not reveal the token.

    It is signed instead of stored: it survives a restart, and a new token ends all sessions.
    """
    content = f"{int(time.time()) + SESSION_SECONDS}.{secrets.token_urlsafe(16)}"
    return f"{content}.{_signature(token, content)}"


def is_session(token: str, value: str) -> bool:
    content, _, signature = value.rpartition(".")
    if not _same(signature, _signature(token, content)):
        return False
    return int(content.partition(".")[0]) > time.time()


def check_access(request: Request, token: str, is_public: bool = False) -> Response | None:
    """The answer to a request without access, or None if it may pass.

    `is_public` is for requests to the address of the reverse proxy, which come over HTTPS.
    """
    cookie = PUBLIC_COOKIE if is_public else SESSION_COOKIE
    is_page = request.method == "GET" and not request.url.path.startswith("/api/")
    if is_page and not is_public and request.url.hostname != STUDIO_HOST:
        moved = RedirectResponse(str(request.url.replace(hostname=STUDIO_HOST)), status_code=303)
        moved.delete_cookie(OLD_COOKIE)
        return moved
    if is_page and _same(request.query_params.get("token", ""), token):
        # Moves the token out of the address, so that it is not in the history or a bookmark.
        signed_in = RedirectResponse("/", status_code=303)
        signed_in.set_cookie(
            cookie,
            new_session(token),
            max_age=SESSION_SECONDS,
            httponly=True,
            secure=is_public,
            samesite="strict",
        )
        return signed_in
    if is_session(token, request.cookies.get(cookie, "")):
        return None
    message = "No access. Open the address with ?token= that the studio prints at the start."
    return JSONResponse({"detail": message}, status_code=401)
