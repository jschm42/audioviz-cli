import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from clipweaver.studio.server import create_app
from clipweaver.studio.settings import Studio
from tests.test_studio_ai import raw_effect

CATALOG = [
    {
        "id": "a/seeing",
        "pricing": {"prompt": "0.000001", "completion": "0.000002"},
        "supported_parameters": ["structured_outputs"],
        "architecture": {"input_modalities": ["text", "image"]},
    },
    {
        "id": "a/auto",
        "pricing": {"prompt": "-1", "completion": "-1"},
        "supported_parameters": ["structured_outputs"],
        "architecture": {"input_modalities": ["text"]},
    },
    {"id": "a/plain", "pricing": {}, "supported_parameters": [], "architecture": {}},
]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    @property
    def fake(self):
        return self.server.fake

    def answer(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        key = self.headers["authorization"].removeprefix("Bearer ")
        self.fake.keys.append(key)
        if self.fake.valid_key in (None, key):
            return True
        self.answer(401, b'{"error": {"message": "bad key"}}')
        return False

    def do_GET(self):
        if self.allowed():
            self.answer(200, json.dumps({"object": "list", "data": CATALOG}).encode())

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if not self.allowed():
            return
        self.fake.requests.append(request)
        if "response_format" in request and not self.fake.knows_schemas:
            self.answer(400, b'{"error": {"message": "response_format unknown"}}')
            return
        base = {"id": "x", "object": "chat.completion.chunk", "created": 1, "model": "m"}
        middle = len(self.fake.reply) // 2
        chunks = [
            {"choices": [{"index": 0, "delta": {"content": part}, "finish_reason": None}]}
            for part in (self.fake.reply[:middle], self.fake.reply[middle:])
        ]
        chunks.append({"choices": [{"index": 0, "delta": {}, "finish_reason": self.fake.finish}]})
        if self.fake.usage:
            chunks.append({"choices": [], "usage": self.fake.usage})
        lines = "".join(f"data: {json.dumps(base | chunk)}\n\n" for chunk in chunks)
        self.answer(200, (lines + "data: [DONE]\n\n").encode(), "text/event-stream")


class FakeServer:
    """Speaks the chat completions API over real HTTP, so that the library is tested too."""

    def __init__(self):
        self.requests, self.keys = [], []
        self.reply = json.dumps({"comment": "ok", "effect": raw_effect()})
        self.finish = "stop"
        self.usage = {"prompt_tokens": 1000, "completion_tokens": 2000, "total_tokens": 3000}
        self.knows_schemas = True
        self.valid_key = None

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.http.fake = self
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


@pytest.fixture
def server():
    fake = FakeServer()
    yield fake
    fake.http.shutdown()
    fake.http.server_close()


@pytest.fixture
def studio(tmp_path, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "MEIN_SERVER_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    config = tmp_path / "home" / "config.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"project_root_dir": str(tmp_path / "root"), "other": 1}))
    return Studio(config)


@pytest.fixture
def client(studio, tmp_path):
    return TestClient(create_app(studio, tmp_path), base_url="http://127.0.0.1:8765")


def add_server(client, server, **changes):
    body = {
        "name": "Mein Server",
        "base_url": server.url + "/",
        "model": "m",
        "input_price": 1,
        "output_price": 10,
    }
    response = client.post("/api/admin/providers", json=body | changes)
    assert response.status_code == 200, response.text
    added = response.json()["added"]
    client.put("/api/admin/active", json={"id": added})
    return added


def test_keys_are_only_in_the_env_file_and_never_sent_back(client, studio, monkeypatch):
    env = studio.providers.env_path
    env.write_text("# von Hand\nOTHER=1\n", encoding="utf-8")
    key = "sk-or-'quoted'#$HOME-123"
    response = client.put("/api/admin/providers/openrouter/key", json={"key": f" {key}\n"})
    everything = response.text + client.get("/api/admin").text + client.get("/api/settings").text
    assert "sk-or" not in everything + studio.config_path.read_text()
    openrouter = studio.providers.get("openrouter")
    assert studio.providers.key(openrouter) == (key, "file")
    assert env.read_text(encoding="utf-8").startswith("# von Hand\nOTHER=1\n")

    monkeypatch.setenv("OPENROUTER_API_KEY", "from-env")
    assert studio.providers.key(openrouter) == (key, "file")
    client.delete("/api/admin/providers/openrouter/key")
    assert studio.providers.key(openrouter) == ("from-env", "environment")
    assert "OTHER=1" in env.read_text(encoding="utf-8")
    bad = client.put("/api/admin/providers/openrouter/key", json={"key": "a\nEVIL=1"})
    assert bad.status_code == 400


def test_claude_uses_the_stored_key(client, studio):
    client.put("/api/admin/providers/anthropic/key", json={"key": "sk-ant-test"})
    assert studio.providers.claude().api_key == "sk-ant-test"


def test_endpoints_can_be_added_changed_and_removed(client, studio, server):
    first, second = add_server(client, server), add_server(client, server)
    assert (first, second) == ("mein_server", "mein_server_2")
    assert studio.providers.get(first).base_url == server.url
    client.put(f"/api/admin/providers/{first}/key", json={"key": "geheim"})
    changed = {"name": "Neu", "base_url": server.url, "model": "n"}
    assert client.put(f"/api/admin/providers/{first}", json=changed).status_code == 200
    assert studio.providers.get(first).model == "n"

    overview = client.delete(f"/api/admin/providers/{first}").json()
    assert [p["id"] for p in overview["providers"]] == ["anthropic", "openrouter", second]
    assert "geheim" not in studio.providers.env_path.read_text(encoding="utf-8")
    client.delete(f"/api/admin/providers/{second}")
    assert client.get("/api/admin").json()["active"] == "anthropic"
    assert json.loads(studio.config_path.read_text())["other"] == 1
    assert client.delete("/api/admin/providers/openrouter").status_code == 400
    for url in ("ftp://x/v1", "file:///etc", "nonsense", "http://user:pw@x/v1"):
        body = {"name": "x", "base_url": url}
        assert client.post("/api/admin/providers", json=body).status_code == 422


def test_effect_is_written_by_an_endpoint(client, studio, server):
    added = add_server(client, server)
    client.put(f"/api/admin/providers/{added}/key", json={"key": "geheim"})
    status = client.get("/api/ai").json()
    assert (status["ready"], status["provider"], status["model"]) == (True, "Mein Server", "m")

    written = client.post("/api/ai/effects", json={"wish": "Regen"}).json()
    assert written["problems"] == []
    assert written["cost"] == pytest.approx(1000 * 1e-6 + 2000 * 10e-6)
    assert set(server.keys) == {"geheim"}
    server.reply = json.dumps({"comment": "gut", "effect": None})
    url = f"/api/ai/effects/{written['session']}/review"
    review = client.post(url, json={"stills": [["Loud", "aGk="]], "findings": []})
    assert review.json()["effect"] is None

    first, second = server.requests
    assert first["response_format"]["json_schema"]["strict"]
    assert [m["role"] for m in second["messages"]] == ["system", "user", "assistant", "user"]
    assert second["messages"][:2] == first["messages"]
    image = second["messages"][3]["content"][1]
    assert image == {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,aGk="}}
    assert [call["model"] for call in studio.budget.calls()] == ["m", "m"]


def test_server_without_schemas_gets_them_in_the_prompt(client, server):
    server.knows_schemas = False
    server.reply = f"<think>hm {{}}</think>\n```json\n{server.reply}\n```"
    add_server(client, server)
    written = client.post("/api/ai/effects", json={"wish": "Regen"}).json()
    assert written["effect"]["name"] == "Test"
    client.post(f"/api/ai/effects/{written['session']}/repair", json={"error": "x"})
    assert ["response_format" in request for request in server.requests] == [True, False, False]
    assert "JSON schema" in server.requests[1]["messages"][0]["content"]


@pytest.mark.parametrize(
    ("reply", "finish"),
    [('{"comment": "ok"}', "stop"), ("Hier ist er", "stop"), ("{", "length")],
)
def test_unusable_answers_are_reported_and_paid_for(client, studio, server, reply, finish):
    server.reply, server.finish = reply, finish
    add_server(client, server)
    assert client.post("/api/ai/effects", json={"wish": "Regen"}).status_code == 424
    assert studio.budget.spent() == pytest.approx(0.021)


def test_free_models_work_when_the_limit_is_reached(client, studio, server):
    studio.budget.max_cost = 0
    add_server(client, server)
    assert client.post("/api/ai/effects", json={"wish": "Regen"}).status_code == 402
    add_server(client, server, input_price=0, output_price=0)
    server.usage = None
    assert client.post("/api/ai/effects", json={"wish": "Regen"}).status_code == 200


def test_openrouter_uses_its_own_prices(client, studio, server, monkeypatch):
    monkeypatch.setattr("clipweaver.studio.providers.OPENROUTER_URL", server.url)
    client.put("/api/admin/active", json={"id": "openrouter"})
    assert "kein Schlüssel" in client.get("/api/ai").json()["message"]
    client.put("/api/admin/providers/openrouter/key", json={"key": "k"})
    assert "kein Modell" in client.get("/api/ai").json()["message"]
    models = client.get("/api/admin/providers/openrouter/models").json()
    assert [(m["id"], m["output_price"], m["images"]) for m in models] == [
        ("a/auto", 25, False),
        ("a/seeing", 2, True),
    ]
    client.put("/api/admin/providers/openrouter", json={"model": "a/fehlt"})
    assert "gibt es bei OpenRouter nicht" in client.get("/api/ai").json()["message"]
    client.put("/api/admin/providers/openrouter", json={"model": "a/seeing"})
    assert client.get("/api/ai").json()["images"]
    assert studio.providers.model().reserve == pytest.approx(0.02 + 0.064)

    server.usage |= {
        "cost": 0.01,
        "is_byok": True,
        "cost_details": {"upstream_inference_cost": 0.2},
    }
    written = client.post("/api/ai/effects", json={"wish": "Regen"}).json()
    assert written["cost"] == pytest.approx(0.21)
    assert server.requests[0]["provider"] == {"require_parameters": True}


def test_wrong_key_is_explained(client, server):
    server.valid_key = "richtig"
    added = add_server(client, server)
    client.put(f"/api/admin/providers/{added}/key", json={"key": "falsch"})
    check = client.get(f"/api/admin/providers/{added}/check").json()
    assert check == {"ready": False, "message": "Mein Server lehnt den Schlüssel ab."}
    assert client.post("/api/ai/effects", json={"wish": "Regen"}).status_code == 409


def test_a_stored_key_stays_with_its_server(client, studio, server):
    added = add_server(client, server)
    url = f"/api/admin/providers/{added}"
    client.put(f"{url}/key", json={"key": "geheim"})
    body = {"name": "Mein Server", "base_url": server.url + "/other", "model": "n"}
    client.put(url, json=body)
    assert studio.providers.key(studio.providers.get(added)) == ("geheim", "file")
    client.put(url, json=body | {"base_url": "http://127.0.0.1:9/v1"})
    assert studio.providers.key(studio.providers.get(added)) == ("", "")


@pytest.mark.parametrize(
    "url", ["https://:key@x.test/v1", "https://k@x.test", "https://x.test/v1?key=1"]
)
def test_addresses_cannot_carry_keys(client, url):
    body = {"name": "x", "base_url": url}
    assert client.post("/api/admin/providers", json=body).status_code == 422
