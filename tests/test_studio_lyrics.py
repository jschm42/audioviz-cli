import re
import threading
import time

import pytest

from clipweaver.studio import listen
from clipweaver.studio.align import Heard, align
from tests.test_studio import (  # noqa: F401 - fixtures
    client,
    needs_ffmpeg,
    project_id,
    studio,
    tone,
    with_song,
)


def sung(*lines):
    """What the recognition reports for (start, text), with half a second per word."""
    return [
        Heard(start + i / 2, start + i / 2 + 0.4, f" {word}")
        for start, text in lines
        for i, word in enumerate(text.split())
    ]


def times(text):
    found = re.findall(r"^\[(\d+):([\d.]+)\]", text, re.MULTILINE)
    return [int(minutes) * 60 + float(seconds) for minutes, seconds in found]


def test_lines_get_the_time_of_their_first_word():
    heard = sung((5, "Don't be afraid tonight"), (12, "The morning lights will come"))
    result = align(
        "[Verse]\n[00:01.00] Don’t be afraid, tonight!\n\nThe morning light will come", heard, 60
    )
    assert result.text.split("\n") == [
        "[Verse]",
        "[00:05.00] Don’t be afraid, tonight!",
        "",
        "[00:12.00] The morning light will come",
    ]
    assert result.guessed == []


def test_tags_are_not_taken_for_sung_words():
    heard = sung((5, "we will rise again"), (12, "chorus of angels"), (20, "carry the water"))
    text = (
        "[Intro] [Guitar Solo]\n[Chorus]:\n[Chorus] We will rise again [x2]\n"
        "[00:09.00] [Verse 2]\nChorus of [softly] angels\n(Carry the water)"
    )
    result = align(text, heard, 60)
    assert result.text.split("\n") == [
        "[Intro] [Guitar Solo]",
        "[Chorus]:",
        "[00:05.00] We will rise again",
        "[Verse 2]",
        "[00:12.00] Chorus of angels",
        "[00:20.00] (Carry the water)",
    ]
    assert (result.lines, result.guessed) == (3, [])


def test_repeated_lines_keep_their_order_when_one_was_not_heard():
    chorus = "we will rise again"
    heard = sung((10, chorus), (20, "carry the burning water"), (30, chorus), (40, chorus))
    result = align(f"{chorus}\ncarry the burning water\n{chorus}\nzzz qqq\n{chorus}", heard, 60)
    assert times(result.text)[:3] == [10, 20, 30]
    assert times(result.text)[4] == 40
    assert result.guessed == ["zzz qqq"]
    assert 31 < times(result.text)[3] < 40


def test_a_first_word_that_reaches_into_the_pause_is_shortened():
    heard = [Heard(10, 20, "Every"), *sung((20, "day the light returns"))]
    assert 19 < times(align("Every day the light returns", heard, 60).text)[0] < 20


def test_line_starts_before_its_first_heard_word():
    start = times(align("Wunderbar strahlende Sonne", sung((10, "Sonne")), 60).text)[0]
    assert 8 < start < 9.5


def test_project_offset_and_repeated_stamps():
    heard = sung((10, "erste zeile"), (20, "zweite strophe"), (30, "erste zeile"))
    result = align(
        "[00:01.00][00:03.00] erste zeile\n[00:02.00] zweite strophe", heard, 60, offset=-1
    )
    assert times(result.text) == [11, 21, 31]


def test_languages_without_spaces():
    heard = [Heard(5, 6, "夜空に"), Heard(9, 10, "星が光る")]
    assert times(align("夜空に\n星が光る", heard, 60).text)[1] == pytest.approx(9.33, abs=0.4)


def test_times_never_go_back_or_past_the_end():
    result = align("\n".join(["hallo welt"] + ["xx yy"] * 8), sung((9.5, "hallo welt")), 10.5)
    found = times(result.text)
    assert found == sorted(set(found)) and found[-1] < 10.5


def test_unrelated_text_is_refused():
    with pytest.raises(ValueError, match="does not match"):
        align("ganz andere Worte", sung((5, "xylophon mumpitz")), 60)


def wait_for(client, url, *states):  # noqa: F811
    for _ in range(200):
        status = client.get(url).json()
        if status["state"] in states:
            return status
        time.sleep(0.05)
    raise AssertionError(status)


@needs_ffmpeg
def test_job_keeps_the_heard_words(client, project_id, tmp_path, monkeypatch):  # noqa: F811
    with_song(client, project_id, tone(tmp_path))
    calls = []

    def recognize(samples, job, language):
        calls.append((len(samples), job.model, language))
        return sung((1, "hallo welt"))

    monkeypatch.setattr(listen, "recognize", recognize)
    url = f"/api/projects/{project_id}/align"
    assert client.get(url).json() == {"state": "none"}
    for text in ("Hallo Welt", "Hallo, schöne Welt"):
        client.post(url, json={"text": text, "language": "de"})
        done = wait_for(client, url, "done", "failed")
        assert done["result"]["text"] == f"[00:01.00] {text}" and done["source"] == text
    assert calls == [(3 * 16000, "small", "de")]
    client.delete(url)
    assert client.get(url).json() == {"state": "none"}
    client.post(url, json={"text": "Mumpitz", "language": "de"})
    assert "does not match" in wait_for(client, url, "failed")["message"]
    assert client.post(url, json={"text": "x", "model": "../böse"}).status_code == 400


@needs_ffmpeg
def test_job_can_be_cancelled(client, project_id, tmp_path, monkeypatch):  # noqa: F811
    with_song(client, project_id, tone(tmp_path))
    started, stopped = threading.Event(), threading.Event()

    def recognize(samples, job, language):
        started.set()
        while not job.cancelled:
            time.sleep(0.01)
        stopped.set()
        raise listen._Cancelled

    monkeypatch.setattr(listen, "recognize", recognize)
    url = f"/api/projects/{project_id}/align"
    client.post(url, json={"text": "Hallo"})
    assert started.wait(10)
    client.delete(url)
    assert stopped.wait(10)
    assert client.get(url).json() == {"state": "none"}
