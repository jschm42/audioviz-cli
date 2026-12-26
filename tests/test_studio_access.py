from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from clipweaver.studio import access, server
from clipweaver.studio.settings import Studio

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi import FastAPI

HOME = "http://clipweaver.localhost:8765"
OLD = "http://127.0.0.1:8765"


@pytest.fixture
def studio(tmp_path: Path) -> Studio:
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"project_root_dir": str(tmp_path / "root")}), encoding="utf-8")
    return Studio(config)


@pytest.fixture
def token(tmp_path: Path) -> str:
    return access.access_token(tmp_path)


@pytest.fixture
def app(studio: Studio, tmp_path: Path, token: str) -> FastAPI:
    return server.create_app(studio, tmp_path, token)


def test_token_is_kept(tmp_path: Path, token: str) -> None:
    assert access.access_token(tmp_path) == token


def test_token_is_required(app: FastAPI, token: str) -> None:
    client = TestClient(app, base_url=HOME)
    for url in ("/", "/api/settings", "/?token=", "/?token=falsch", "/?token=%C3%A4"):
        assert client.get(url).status_code == 401
    assert client.get(f"/api/settings?token={token}").status_code == 401
    assert client.post(f"/api/projects?token={token}", json={"title": "x"}).status_code == 401


def test_signing_in_gives_a_session_without_the_token(app: FastAPI, token: str) -> None:
    client = TestClient(app, base_url=HOME)
    response = client.get("/", params={"token": token}, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/")
    cookie = response.headers["set-cookie"]
    assert token not in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert "Domain" not in cookie
    assert client.get("/api/settings").status_code == 200
    assert client.get("/api/settings", headers={"host": "evil.example"}).status_code == 403


def test_other_addresses_lead_to_the_own_host_and_get_no_session(app: FastAPI, token: str) -> None:
    client = TestClient(app, base_url=OLD, cookies={access.OLD_COOKIE: token})
    response = client.get("/", params={"token": token}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == f"{HOME}/?token={token}"
    assert access.SESSION_COOKIE not in response.headers["set-cookie"]
    assert f'{access.OLD_COOKIE}=""' in response.headers["set-cookie"]
    assert client.get("/api/settings").status_code == 401


def test_sessions_expire_and_cannot_be_forged(token: str, monkeypatch: pytest.MonkeyPatch) -> None:
    session = access.new_session(token)
    assert access.is_session(token, session)
    assert not access.is_session("new token", session)
    for forged in ("", ".", "ä", token, f"9{session}", session[:-1]):
        assert not access.is_session(token, forged)
    later = access.time.time() + access.SESSION_SECONDS + 1
    monkeypatch.setattr(access.time, "time", lambda: later)
    assert not access.is_session(token, session)


@pytest.mark.parametrize(
    ("host", "status", "opened"), [("127.0.0.1", 200, [f"{OLD}/"]), ("0.0.0.0", 401, [])]
)
def test_only_a_reachable_studio_needs_a_token_and_opens_no_browser(
    studio: Studio,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    host: str,
    status: int,
    opened: list[str],
) -> None:
    answers: list[int] = []
    addresses: list[str] = []

    class Now:
        def __init__(self, _: float, call: object, args: list[str]) -> None:
            assert call is server.webbrowser.open
            addresses.extend(args)

        def start(self) -> None:
            pass

    def run(app: FastAPI, **_: object) -> None:
        answers.append(TestClient(app, base_url=OLD).get("/api/settings").status_code)

    monkeypatch.setattr(server, "STATIC_DIR", tmp_path)
    monkeypatch.setattr(server.threading, "Timer", Now)
    monkeypatch.setattr(server.uvicorn, "run", run)
    server.run_studio(studio, host=host)
    assert (answers, addresses) == ([status], opened)
