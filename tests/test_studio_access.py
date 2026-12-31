from __future__ import annotations

import json
import socket
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from clipweaver.config import ConfigError
from clipweaver.studio import access, loopback, server
from clipweaver.studio.accounts import SETUP_FILE, Accounts
from clipweaver.studio.settings import Studio

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi import FastAPI

HOME = "http://clipweaver.localhost:8765"
OLD = "http://127.0.0.1:8765"
PUBLIC = "https://192.168.1.5:8443"
JEAN = {"name": "Jean", "password": "correct horse"}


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
def accounts(tmp_path: Path) -> Accounts:
    accounts = Accounts(tmp_path)
    accounts.set_up(accounts.setup_code, **JEAN)
    return accounts


@pytest.fixture
def app(studio: Studio, tmp_path: Path, accounts: Accounts) -> FastAPI:
    return server.create_app(studio, tmp_path, accounts)


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    client = TestClient(app, base_url=HOME)
    assert client.post("/api/session", json=JEAN).json()["name"] == "Jean"
    return client


def test_api_needs_a_session(app: FastAPI) -> None:
    client = TestClient(app, base_url=HOME)
    for url in ("/api/settings", "/api/users", "/api/projects", "/api/about", "/api/session/x"):
        assert client.get(url).status_code == 401
    assert client.post("/api/projects", json={"title": "x"}).status_code == 401
    assert client.get("/api/session").json() == {"required": True, "setup": False, "user": None}


def test_forged_host_does_not_make_the_api_a_page(app: FastAPI) -> None:
    client = TestClient(app, base_url=HOME)
    for host in ("clipweaver.localhost/x?", "clipweaver.localhost/x#", "clipweaver.localhost:1/x?"):
        assert client.get("/api/settings", headers={"host": host}).status_code == 401


def test_pages_are_open_so_that_one_can_sign_in(
    studio: Studio, tmp_path: Path, accounts: Accounts, monkeypatch: pytest.MonkeyPatch
) -> None:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("studio", encoding="utf-8")
    monkeypatch.setattr(server, "STATIC_DIR", static)
    client = TestClient(server.create_app(studio, tmp_path, accounts), base_url=HOME)
    assert client.get("/").text == "studio"
    assert client.get("/../users.json").status_code == 404
    assert client.get("/%2e%2e/users.json").status_code == 404


def test_signing_in_gives_a_strict_session(app: FastAPI) -> None:
    client = TestClient(app, base_url=HOME)
    response = client.post("/api/session", json={**JEAN, "name": " jean "})
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{access.SESSION_COOKIE}=")
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert "Domain" not in cookie
    assert client.get("/api/settings").status_code == 200
    assert client.get("/api/settings", headers={"host": "evil.example"}).status_code == 403
    client.delete("/api/session")
    assert client.get("/api/settings").status_code == 401


def test_wrong_password_and_unknown_name_get_the_same_answer(app: FastAPI) -> None:
    client = TestClient(app, base_url=HOME)
    answers = [
        client.post("/api/session", json={"name": name, "password": "wrong password"})
        for name in ("Jean", "Nobody")
    ]
    assert [answer.status_code for answer in answers] == [403, 403]
    assert answers[0].json() == answers[1].json()
    assert "set-cookie" not in answers[0].headers


def test_first_user_needs_the_setup_code(studio: Studio, tmp_path: Path) -> None:
    accounts = Accounts(tmp_path)
    client = TestClient(server.create_app(studio, tmp_path, accounts), base_url=HOME)
    assert client.get("/api/session").json()["setup"] is True
    url = "/api/session/setup"
    assert client.post(url, json={**JEAN, "code": "wrong"}).status_code == 403
    assert client.get("/api/users").status_code == 401
    code = accounts.setup_code
    assert client.post(url, json={**JEAN, "code": code}).status_code == 200
    assert [user["name"] for user in client.get("/api/users").json()] == ["Jean"]
    assert (
        client.post(url, json={"name": "x", "password": "password", "code": code}).status_code
        == 403
    )


def test_users_are_managed_without_showing_passwords(client: TestClient, app: FastAPI) -> None:
    body = {"name": "Anna", "password": "anna-password"}
    users = client.post("/api/users", json=body).json()
    assert [set(user) for user in users] == [{"id", "name"}] * 2
    assert client.post("/api/users", json={**body, "name": "ANNA"}).status_code == 400
    assert client.post("/api/users", json={"name": "Ben", "password": "short"}).status_code == 422
    assert client.post("/api/users", json={**body, "name": "  "}).status_code == 422

    anna = TestClient(app, base_url=HOME)
    assert anna.post("/api/session", json=body).status_code == 200
    jean, other = users
    assert client.delete(f"/api/users/{jean['id']}").status_code == 400
    assert len(client.delete(f"/api/users/{other['id']}").json()) == 1
    assert anna.get("/api/projects").status_code == 401


def test_new_password_ends_all_other_sessions(client: TestClient, app: FastAPI) -> None:
    phone = TestClient(app, base_url=HOME)
    phone.post("/api/session", json=JEAN)
    jean = client.get("/api/session").json()["user"]["id"]
    body = {"password": "another password"}
    assert client.put(f"/api/users/{jean}/password", json=body).status_code == 200
    assert client.get("/api/projects").status_code == 200
    assert phone.get("/api/projects").status_code == 401
    assert phone.post("/api/session", json=JEAN).status_code == 403


def test_other_addresses_lead_to_the_own_host_and_get_no_session(app: FastAPI) -> None:
    client = TestClient(app, base_url=OLD, cookies={access.OLD_COOKIE: "old"})
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == f"{HOME}/"
    assert f'{access.OLD_COOKIE}=""' in response.headers["set-cookie"]
    answer = client.post("/api/session", json=JEAN)
    assert answer.status_code == 403
    assert "set-cookie" not in answer.headers


def test_studio_without_accounts_needs_no_sign_in(studio: Studio, tmp_path: Path) -> None:
    client = TestClient(server.create_app(studio, tmp_path), base_url=OLD)
    assert client.get("/api/session").json()["required"] is False
    assert client.get("/api/users").status_code == 404


@pytest.fixture
def proxied(studio: Studio, tmp_path: Path, accounts: Accounts) -> FastAPI:
    return server.create_app(studio, tmp_path, accounts, access.public_host(PUBLIC))


def test_reverse_proxy_needs_a_user_and_gets_a_secure_session(proxied: FastAPI) -> None:
    client = TestClient(proxied, base_url=PUBLIC)
    assert client.get("/api/settings").status_code == 401
    cookie = client.post("/api/session", json=JEAN).headers["set-cookie"]
    assert cookie.startswith(f"{access.PUBLIC_COOKIE}=")
    assert "Secure" in cookie
    assert "HttpOnly" in cookie
    assert client.get("/api/settings").status_code == 200

    body = {"title": "x"}
    assert client.post("/api/projects", json=body, headers={"origin": PUBLIC}).status_code == 200
    for origin in ("http://192.168.1.5:8443", "https://192.168.1.5", "https://evil.example"):
        headers = {"origin": origin}
        assert client.post("/api/projects", json=body, headers=headers).status_code == 403
        assert client.post("/api/session", json=JEAN, headers=headers).status_code == 403


def test_only_the_named_public_address_is_accepted(app: FastAPI, proxied: FastAPI) -> None:
    for host in ("192.168.1.5", "192.168.1.5:9000", "192.168.1.6:8443", "evil.example"):
        client = TestClient(proxied, base_url=f"https://{host}")
        assert client.get("/api/session").status_code == 403
    assert TestClient(app, base_url=PUBLIC).get("/api/session").status_code == 403
    local = TestClient(proxied, base_url=HOME)
    assert local.post("/api/session", json=JEAN).status_code == 200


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


@pytest.mark.parametrize(
    ("host", "public_url", "base_url", "status"),
    [
        ("127.0.0.1", None, OLD, 200),
        ("0.0.0.0", None, HOME, 401),
        ("127.0.0.1", PUBLIC, HOME, 401),
    ],
)
def test_only_a_reachable_studio_needs_accounts(
    studio: Studio,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    host: str,
    public_url: str | None,
    base_url: str,
    status: int,
    port: int,
    capsys: pytest.CaptureFixture[str],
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
        client = TestClient(self.config.app, base_url=base_url)
        answers.append(client.get("/api/settings").status_code)
        assert bool(sockets) == (status == 401)
        for sock in sockets or []:
            sock.close()

    monkeypatch.setattr(server, "STATIC_DIR", tmp_path)
    monkeypatch.setattr(server.threading, "Timer", Now)
    monkeypatch.setattr(server.uvicorn.Server, "run", run)
    server.run_studio(studio, host=host, port=port, public_url=public_url)
    address = base_url.replace("8765", str(port))
    assert (answers, addresses) == ([status], [f"{address}/"])
    code = tmp_path / SETUP_FILE
    assert code.exists() == (status == 401)
    assert not code.exists() or code.read_text(encoding="utf-8") in capsys.readouterr().out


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
