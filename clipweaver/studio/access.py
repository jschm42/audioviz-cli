"""Access to a studio that others could reach: signing in, then a session in a cookie."""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fastapi import FastAPI, Request  # noqa: TC002 - FastAPI reads it
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from clipweaver.config import ConfigError
from clipweaver.studio.accounts import SESSION_SECONDS, AccountError, Name, Password

if TYPE_CHECKING:
    from clipweaver.studio.accounts import Accounts, User

# Browsers send a cookie to every port of a host, so on 127.0.0.1 all other local programs
# would get it. Browsers resolve names below .localhost to this computer by themselves.
STUDIO_HOST = "clipweaver.localhost"
SESSION_COOKIE = "clipweaver_session"
# Browsers accept this prefix only over HTTPS and only from the host itself.
PUBLIC_COOKIE = "__Host-clipweaver_session"
# Held the token itself on 127.0.0.1 in earlier versions.
OLD_COOKIE = "clipweaver_token"
SESSION_URL = "/api/session"
SETUP_URL = "/api/session/setup"
# What the page needs before somebody has signed in.
OPEN_URLS = {SESSION_URL, SETUP_URL}


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SignInBody(_Body):
    name: str = Field(max_length=200)
    password: str = Field(max_length=200)


class NewUserBody(_Body):
    name: Name
    password: Password


class SetupBody(NewUserBody):
    code: str = Field(max_length=40)


class PasswordBody(_Body):
    password: Password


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


def check_access(request: Request, accounts: Accounts, is_public: bool = False) -> Response | None:
    """The answer to a request without access, or None if it may pass.

    `is_public` is for requests to the address of the reverse proxy, which come over HTTPS.
    """
    # Not from request.url, which a forged Host header can change.
    path = request.scope["path"]
    is_page = not path.startswith("/api/")
    if not is_public and request.url.hostname != STUDIO_HOST:
        if not is_page or request.method != "GET":
            message = f"Open the studio under http://{STUDIO_HOST} with the port of this address."
            return JSONResponse({"detail": message}, status_code=403)
        moved = RedirectResponse(str(request.url.replace(hostname=STUDIO_HOST)), status_code=303)
        moved.delete_cookie(OLD_COOKIE)
        return moved
    request.state.is_public = is_public
    cookie = PUBLIC_COOKIE if is_public else SESSION_COOKIE
    request.state.user = accounts.session_user(request.cookies.get(cookie, ""))
    # The pages are the same for everyone and show nothing without the API.
    if is_page or path in OPEN_URLS or request.state.user:
        return None
    return JSONResponse({"detail": "Sign in to continue."}, status_code=401)


def _start_session(
    request: Request, response: Response, accounts: Accounts, user: User
) -> dict[str, str]:
    is_public = request.state.is_public
    response.set_cookie(
        PUBLIC_COOKIE if is_public else SESSION_COOKIE,
        accounts.new_session(user),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=is_public,
        samesite="strict",
    )
    return {"id": user.id, "name": user.name}


def add_access_routes(app: FastAPI, accounts: Accounts | None) -> None:
    if accounts is None:

        @app.get(SESSION_URL)
        def no_session() -> dict:
            return {"required": False, "setup": False, "user": None}

        return
    _add_session_routes(app, accounts)
    _add_user_routes(app, accounts)


def _add_session_routes(app: FastAPI, accounts: Accounts) -> None:
    @app.get(SESSION_URL)
    def session(request: Request) -> dict:
        user = request.state.user
        return {
            "required": True,
            "setup": bool(accounts.setup_code),
            "user": user and {"id": user.id, "name": user.name},
        }

    @app.post(SESSION_URL)
    def sign_in(body: SignInBody, request: Request, response: Response) -> dict:
        user = accounts.sign_in(body.name, body.password)
        return _start_session(request, response, accounts, user)

    @app.post(SETUP_URL)
    def set_up(body: SetupBody, request: Request, response: Response) -> dict:
        user = accounts.set_up(body.code, body.name, body.password)
        return _start_session(request, response, accounts, user)

    @app.delete(SESSION_URL)
    def sign_out(request: Request, response: Response) -> dict:
        is_public = request.state.is_public
        response.delete_cookie(
            PUBLIC_COOKIE if is_public else SESSION_COOKIE,
            httponly=True,
            secure=is_public,
            samesite="strict",
        )
        return {"signedOut": True}


def _add_user_routes(app: FastAPI, accounts: Accounts) -> None:
    def names() -> list[dict[str, str]]:
        return [{"id": user.id, "name": user.name} for user in accounts.list()]

    @app.get("/api/users")
    def list_users() -> list[dict]:
        return names()

    @app.post("/api/users")
    def add_user(body: NewUserBody) -> list[dict]:
        accounts.add(body.name, body.password)
        return names()

    @app.put("/api/users/{user_id}/password")
    def change_password(
        user_id: str, body: PasswordBody, request: Request, response: Response
    ) -> dict:
        user = accounts.set_password(user_id, body.password)
        if user.id == request.state.user.id:
            _start_session(request, response, accounts, user)
        return {"saved": True}

    @app.delete("/api/users/{user_id}")
    def remove_user(user_id: str, request: Request) -> list[dict]:
        if user_id == request.state.user.id:
            raise AccountError("You cannot delete yourself. Another user can do that.")
        accounts.remove(user_id)
        return names()
