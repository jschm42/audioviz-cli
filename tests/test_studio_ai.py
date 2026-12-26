import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from clipweaver.studio import shader_test
from clipweaver.studio.ai import find_problems, from_frontend, to_frontend
from clipweaver.studio.library import EffectLibrary
from clipweaver.studio.media import Media
from clipweaver.studio.models import PRICES, ClaudeModel
from clipweaver.studio.shader_test import ShaderTest, create_test_app


def raw_effect(**changes):
    param = {
        "name": "size",
        "label": "Größe",
        "min": 0,
        "max": 1,
        "value": 0.5,
        "mod_source": "bass",
        "mod_amount": 0.2,
    }
    effect = {
        "name": "Test",
        "blend": "screen",
        "history_seconds": 0,
        "palette": ["#000000"] * 5,
        "params": [param],
        "shader": "uniform float p_size;\nvec4 effect(vec2 uv) { return vec4(p_size); }",
    }
    return {**effect, **changes}


class FakeClient:
    """Stands in for anthropic.Anthropic and records what would be sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        self.messages = self

    def stream(self, **request):
        self.requests.append(request)
        reply = self.replies.pop(0)
        stop = reply if isinstance(reply, str) else "end_turn"
        text = SimpleNamespace(type="text", text=json.dumps(reply))
        usage = SimpleNamespace(**dict.fromkeys(PRICES, 0) | {"output_tokens": 5000})
        self.message = SimpleNamespace(stop_reason=stop, content=[text], usage=usage)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def get_final_message(self):
        return self.message


def open_test(tmp_path, client, max_cost=6.0):
    test = ShaderTest(client, tmp_path / "out", max_cost)
    app = create_test_app(test, tmp_path / "a.wav", Media("ffmpeg"))
    return test, TestClient(app, base_url="http://127.0.0.1:8766")


def test_valid_effect_has_no_problems_and_keeps_its_music_coupling():
    raw = raw_effect()
    assert find_problems(raw) == []
    effect = to_frontend(raw, "x")
    assert effect["params"]["size"]["mod"] == {"source": "bass", "amount": 0.2}
    assert effect["historySeconds"] == 0
    assert from_frontend(effect) == raw


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"shader": "uniform float p_size; void main() {}"}, "no function"),
        ({"shader": raw_effect()["shader"] + "void f() { while (true) {} }"}, "while"),
        ({"shader": "vec4 effect(vec2 uv) { return vec4(1); }"}, "slider uniforms"),
        ({"palette": ["#000"] * 5}, "palette"),
        ({"history_seconds": 3}, "u_prev"),
        ({"history_seconds": 99}, "between 0 and 15"),
        ({"params": [{**raw_effect()["params"][0], "value": 7}]}, "min < max"),
    ],
)
def test_contract_violations_are_reported(changes, expected):
    assert any(expected in problem for problem in find_problems(raw_effect(**changes)))


def test_words_in_comments_are_not_violations():
    shader = raw_effect()["shader"] + "\n// do not use u_prev while testing void main()"
    assert find_problems(raw_effect(shader=shader)) == []


def test_repair_appends_to_the_same_conversation(tmp_path):
    reply = {"comment": "ok", "effect": raw_effect()}
    client = FakeClient(reply, reply, {"comment": "passt", "effect": None})
    test, http = open_test(tmp_path, client)
    assert http.post("/api/shader-test/vhs/write").json()["problems"] == []
    assert http.post("/api/shader-test/vhs/repair", json={"error": "ERROR: 0:3"}).status_code == 200
    body = {"stills": [["Loud", "aGk="]], "findings": []}
    assert http.post("/api/shader-test/vhs/review", json=body).json()["effect"] is None

    first, second, third = (request["messages"] for request in client.requests)
    assert second[:1] == first
    assert third[:3] == second
    assert "ERROR: 0:3" in second[2]["content"]
    assert [request["system"] for request in client.requests].count(
        client.requests[0]["system"]
    ) == 3
    assert [call["kind"] for call in test.budget.calls()] == ["write", "repair", "review"]
    assert test.budget.spent() == pytest.approx(3 * 5000 * PRICES["output_tokens"])


def test_budget_stops_before_a_call_could_exceed_it(tmp_path):
    client = FakeClient({"comment": "", "effect": raw_effect()})
    _, http = open_test(tmp_path, client, max_cost=ClaudeModel.reserve + 0.05)
    assert http.post("/api/shader-test/vhs/write").status_code == 200  # costs 0.10
    assert http.post("/api/shader-test/ozean/write").status_code == 402
    assert len(client.requests) == 1


def test_parallel_calls_wait_instead_of_hitting_the_limit(tmp_path):
    reply = {"comment": "", "effect": raw_effect()}
    client = FakeClient(reply, reply)
    entered, release = threading.Event(), threading.Event()

    def slow_answer():
        entered.set()
        release.wait(5)
        return client.message

    client.get_final_message = slow_answer
    test, _ = open_test(tmp_path, client, max_cost=ClaudeModel.reserve * 1.5)
    with ThreadPoolExecutor() as pool:
        first = pool.submit(test.start, "vhs")
        assert entered.wait(5)
        second = pool.submit(test.start, "ozean")
        time.sleep(0.2)
        assert len(client.requests) == 1
        release.set()
        assert first.result(5) and second.result(5)
    assert len(client.requests) == 2


def test_unusable_answer_is_paid_for_and_reported(tmp_path):
    test, http = open_test(tmp_path, FakeClient("refusal"))
    assert http.post("/api/shader-test/vhs/write").status_code == 424
    assert test.budget.spent() > 0


def test_lost_connection_counts_as_the_worst_case(tmp_path):
    client = FakeClient()  # no reply left: raises like a broken stream
    test, _ = open_test(tmp_path, client)
    with pytest.raises(IndexError):
        test.start("vhs")
    assert test.budget.spent() == pytest.approx(ClaudeModel.reserve)


def test_results_survive_a_restart_and_open_in_the_studio(tmp_path):
    test, http = open_test(tmp_path, FakeClient())
    record = {"id": "vhs", "status": "works", "first_try": True, "metrics": {"ms": 4.2}}
    body = {
        "record": record,
        "effect": to_frontend(raw_effect(), "vhs"),
        "stills": [["Loud", "aGk="]],
    }
    assert http.post("/api/shader-test/vhs/result", json=body).status_code == 200
    assert http.get("/api/shader-test/vhs/still/1").content == b"hi"

    _, again = open_test(tmp_path, FakeClient())
    done = [s["id"] for s in again.get("/api/shader-test").json()["styles"] if s["done"]]
    assert done == ["vhs"]
    assert "| Worked right away | 1 of 1 |" in (test.out_dir / "report.md").read_text(
        encoding="utf-8"
    )

    library = EffectLibrary(tmp_path)
    library.add_file(json.loads((test.out_dir / "effects" / "vhs.json").read_text("utf-8")))
    assert [entry.effect.name for entry in library.list()] == ["Test"]


def test_there_are_twenty_styles():
    assert len(shader_test.STYLES) == 20
