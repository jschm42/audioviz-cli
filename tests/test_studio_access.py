from __future__ import annotations

import json
import socket
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from clipweaver.config import ConfigError
from clipweaver.studio import access, loopback, server
from clipweaver.studio.settings import Studio

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi import FastAPI

HOME = "http://clipweaver.localhost:8765"
OLD = "http://127.0.0.1:8765"
PUBLIC = "https://192.168.1.5:8443"


@pytest.fixture
def studio(tmp_path: Path) -> Studio:
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"project_root_dir": str(tmp_path / "root")}), encoding="utf-8")
    return Studio(config)


@pytest.fixture
def port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as free:
        return free.getsockname()[1]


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


@pytest.fixture
def proxied(studio: Studio, tmp_path: Path, token: str) -> FastAPI:
    return server.create_app(studio, tmp_path, token, access.public_host(PUBLIC))


def test_reverse_proxy_needs_the_token_and_gets_a_secure_session(
    proxied: FastAPI, token: str
) -> None:
    client = TestClient(proxied, base_url=PUBLIC)
    assert client.get("/").status_code == 401
    response = client.get("/", params={"token": token}, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/")
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{access.PUBLIC_COOKIE}=")
    assert "Secure" in cookie
    assert "HttpOnly" in cookie
    assert client.get("/api/settings").status_code == 200

    body = {"title": "x"}
    assert client.post("/api/projects", json=body, headers={"origin": PUBLIC}).status_code == 200
    for origin in ("http://192.168.1.5:8443", "https://192.168.1.5", "https://evil.example"):
        headers = {"origin": origin}
        assert client.post("/api/projects", json=body, headers=headers).status_code == 403


def test_only_the_named_public_address_is_accepted(
    app: FastAPI, proxied: FastAPI, token: str
) -> None:
    for host in ("192.168.1.5", "192.168.1.5:9000", "192.168.1.6:8443", "evil.example"):
        assert TestClient(proxied, base_url=f"https://{host}").get("/").status_code == 403
    assert TestClient(app, base_url=PUBLIC).get("/").status_code == 403
    local = TestClient(proxied, base_url=HOME)
    assert local.get("/", params={"token": token}, follow_redirects=False).status_code == 303


@pytest.mark.parametrize(
    ("url", "host"),
    [
        ("https://Studio.lan/", "studio.lan"),
        ("https://studio.lan:443", "studio.lan"),
        ("https://[fd00::5]:8443", "[fd00::5]:8443"),
    ],
)
def test_public_host_is_what_browsers_send(url: str, host: str) -> None:
    assert access.public_host(url) == host


@pytest.mark.parametrize(
    "url",
    ["http://a.lan", "a.lan:8443", "https://https://a.lan:8443", "https://a.lan/x", "https://a:b"],
)
def test_wrong_public_addresses_are_refused(url: str) -> None:
    with pytest.raises(ConfigError, match="must look like"):
        access.public_host(url)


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
    ("host", "public_url", "status", "opens"),
    [
        ("127.0.0.1", None, 200, True),
        ("0.0.0.0", None, 401, False),
        ("127.0.0.1", PUBLIC, 401, False),
    ],
)
def test_only_a_reachable_studio_needs_a_token_and_opens_no_browser(
    studio: Studio,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    host: str,
    public_url: str | None,
    status: int,
    opens: bool,
    port: int,
) -> None:
    answers: list[int] = []
    addresses: list[str] = []

    class Now:
        def __init__(self, _: float, call: object, args: list[str]) -> None:
            assert call is server.webbrowser.open
            addresses.extend(args)

        def start(self) -> None:
            pass

    def run(self: server.uvicorn.Server, sockets: list[socket.socket] | None) -> None:
        client = TestClient(self.config.app, base_url=OLD)
        answers.append(client.get("/api/settings").status_code)
        assert bool(sockets) == (status == 401)
        for sock in sockets or []:
            sock.close()

    monkeypatch.setattr(server, "STATIC_DIR", tmp_path)
    monkeypatch.setattr(server.threading, "Timer", Now)
    monkeypatch.setattr(server.uvicorn.Server, "run", run)
    server.run_studio(studio, host=host, port=port, public_url=public_url)
    assert (answers, addresses) == ([status], [f"http://127.0.0.1:{port}/"] if opens else [])


def has_ipv6() -> bool:
    try:
        with socket.create_server(("::1", 0), family=socket.AF_INET6):
            return True
    except OSError:
        return False


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "127.0.0.2"])
def test_studio_owns_the_port_on_both_loopback_addresses(host: str, port: int) -> None:
    if not has_ipv6():
        pytest.skip("needs IPv6")
    sockets = loopback.open_sockets(host, port)
    try:
        for address in ("127.0.0.1", "::1"):
            socket.create_connection((address, port), 3).close()
    finally:
        for sock in sockets:
            sock.close()


@pytest.mark.parametrize("address", ["127.0.0.1", "::1"])
def test_studio_does_not_start_if_another_program_has_the_port(address: str, port: int) -> None:
    if address == "::1" and not has_ipv6():
        pytest.skip("needs IPv6")
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    with (
        socket.create_server((address, port), family=family),
        pytest.raises(ConfigError, match=f"Cannot listen on .*{port}"),
    ):
        loopback.open_sockets("0.0.0.0", port)
    # Nothing stays open after the error.
    for sock in loopback.open_sockets("0.0.0.0", port):
        sock.close()


def test_studio_starts_without_ipv6(port: int, monkeypatch: pytest.MonkeyPatch) -> None:
    listen = loopback._listen

    def without_ipv6(family: int, address: str, number: int) -> socket.socket:
        if family == socket.AF_INET6:
            raise OSError(loopback.errno.EADDRNOTAVAIL, "not available")
        return listen(family, address, number)

    monkeypatch.setattr(loopback, "_listen", without_ipv6)
    sockets = loopback.open_sockets("0.0.0.0", port)
    assert len(sockets) == 1
    sockets[0].close()
