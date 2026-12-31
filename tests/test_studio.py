import json
import shutil
import wave
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from fastapi.testclient import TestClient

from clipweaver.make_ass import generate_ass
from clipweaver.studio.analysis import SAMPLE_RATE, SCALARS, analyze
from clipweaver.studio.legacy import _center
from clipweaver.studio.lyrics import import_lyrics, timed_lines
from clipweaver.studio.media import build_mux_command
from clipweaver.studio.models import ClaudeModel
from clipweaver.studio.projects import Effect, Project
from clipweaver.studio.providers import AccessError
from clipweaver.studio.server import create_app
from clipweaver.studio.settings import Studio
from tests.test_studio_ai import FakeClient, raw_effect

BEAT = SCALARS.index("beat")
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg on PATH")


def click_track(times, duration):
    samples = np.zeros(int(duration * SAMPLE_RATE), np.float32)
    click = np.random.default_rng(1).uniform(-0.8, 0.8, 400).astype(np.float32)
    for time in times:
        start = int(time * SAMPLE_RATE)
        samples[start : start + len(click)] = click
    return samples


@pytest.mark.parametrize("fps", [30, 60])
def test_beats_land_on_the_frame_showing_the_click(fps):
    times = [1.0, 1.5, 2.25, 40.1]
    result = analyze(click_track(times, 41), fps)
    beats = np.flatnonzero(result.frames[:, BEAT] == 1.0)
    assert result.frame_count == 41 * fps
    assert len(beats) == len(times)
    for beat, time in zip(beats, times, strict=True):
        assert abs(beat - int(time * fps)) <= 1


def test_silence_has_no_beats_or_nan():
    result = analyze(np.zeros(SAMPLE_RATE, np.float32), 30)
    assert np.isfinite(result.frames).all()
    assert not result.frames[:, : len(SCALARS)].any()


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config = tmp_path / "home" / "config.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"project_root_dir": str(tmp_path / "root"), "other": 1}))
    return Studio(config)


@pytest.fixture
def client(studio, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    return TestClient(create_app(studio, work), base_url="http://127.0.0.1:8765")


@pytest.fixture
def project_id(client):
    return client.post("/api/projects", json={"title": "Mein Söng!"}).json()["id"]


def with_song(client, project_id, content=b"RIFF"):
    url = f"/api/projects/{project_id}"
    path = client.put(f"{url}/upload/audio", params={"name": "s.wav"}, content=content).json()[
        "path"
    ]
    project = client.get(url).json() | {"audio": path}
    assert client.put(url, json=project).status_code == 200
    return project


def tone(tmp_path, seconds=3):
    time = np.arange(seconds * SAMPLE_RATE) / SAMPLE_RATE
    samples = (np.sin(time * 2 * np.pi * 220) * (0.2 + 0.1 * np.sin(time * 4)) * 32767).astype(
        "<i2"
    )
    file = tmp_path / "tone.wav"
    with wave.open(str(file), "wb") as handle:
        handle.setparams((1, 2, SAMPLE_RATE, 0, "NONE", ""))
        handle.writeframes(samples.tobytes())
    return file.read_bytes()


def test_rejects_foreign_host_and_origin(client):
    body = {"title": "x"}
    for headers in (
        {"host": "evil.example"},
        {"origin": "http://evil.example"},
        {"origin": "null"},
        {"origin": "http://localhost:5173"},
    ):
        assert client.post("/api/projects", json=body, headers=headers).status_code == 403
    own = {"origin": str(client.base_url).rstrip("/")}
    assert client.post("/api/projects", json=body, headers=own).status_code == 200


def test_project_survives_saving_and_wrong_values_are_refused(client, project_id):
    assert project_id == "Mein-Soeng"
    url = f"/api/projects/{project_id}"
    project = client.get(url).json()
    project["text"]["items"][0]["style"] |= {"size": 9, "font": "builtin/cinzel"}
    project["mastering"]["loudnorm"]["I"] = -10
    assert client.put(url, json=project).status_code == 200
    assert client.get(url).json() == project

    for change in ({"unknown": 1}, {"canvas": {"width": 1001}}, {"audio": "../../secret.wav"}):
        assert client.put(url, json=project | change).status_code == 422
    broken = project | {"mastering": {"compressor": {"ratio": 0.5}}}
    assert "ratio" in client.put(url, json=broken).text
    assert client.get(url).json() == project


def test_same_title_gets_its_own_folder_and_delete_keeps_the_files(client, studio, project_id):
    second = client.post("/api/projects", json={"title": "Mein Söng!"}).json()["id"]
    assert second != project_id
    with_song(client, project_id, b"music")
    client.delete(f"/api/projects/{project_id}")
    assert [p["id"] for p in client.get("/api/projects").json()] == [second]
    assert [f.read_bytes() for f in studio.store.root.glob(".trash/*/assets/s.wav")] == [b"music"]


def test_single_text_of_an_older_project_becomes_the_first_of_the_list(client, project_id, studio):
    file = studio.store.folder(project_id) / "studio.json"
    project = json.loads(file.read_text(encoding="utf-8"))
    style = project["text"]["items"][0]["style"] | {"font": "assets/own.ttf"}
    project["text"] = {"enabled": False, "content": "Hello", "style": style}
    file.write_text(json.dumps(project), encoding="utf-8")

    text = client.get(f"/api/projects/{project_id}").json()["text"]
    assert not text["enabled"]
    assert (text["mode"], text["fade"]) == ("together", 0)
    assert [(item["content"], item["style"]) for item in text["items"]] == [("Hello", style)]


def test_text_looks_are_saved_and_missing_in_older_projects(client, project_id, studio):
    url = f"/api/projects/{project_id}"
    project = client.get(url).json()
    look = {
        "opacity": 0.5,
        "gradient": "vertical",
        "color_end": "#112233",
        "glow_color": "#445566",
        "glow_opacity": 0.8,
        "glow_size": 60,
        "animation": "letters",
        "animation_seconds": 2,
    }
    styles = [project["lyrics"]["style"], project["text"]["items"][0]["style"]]
    for style in styles:
        style |= look
    assert client.put(url, json=project).status_code == 200
    assert client.get(url).json() == project
    for wrong in ({"opacity": 2}, {"gradient": "round"}, {"animation": "spin"}):
        lyrics = project["lyrics"] | {"style": styles[0] | wrong}
        assert client.put(url, json=project | {"lyrics": lyrics}).status_code == 422

    for style in styles:
        for name in look:
            del style[name]
    (studio.store.folder(project_id) / "studio.json").write_text(json.dumps(project))
    old = client.get(url).json()
    for style in (old["lyrics"]["style"], old["text"]["items"][0]["style"]):
        plain = (style["opacity"], style["gradient"], style["glow_opacity"], style["animation"])
        assert plain == (1, "none", 0, "none")


def test_images_are_saved_and_missing_in_older_projects(client, project_id, studio):
    url = f"/api/projects/{project_id}"
    assert client.put(f"{url}/upload/image", params={"name": "a.mp4"}, content=b"x").is_error
    upload = client.put(f"{url}/upload/image", params={"name": "Logo.png"}, content=b"x").json()
    project = client.get(url).json()
    project["images"]["items"] = [{"src": upload["path"], "size": 20}]
    assert client.put(url, json=project).status_code == 200
    [item] = client.get(url).json()["images"]["items"]
    assert (item["src"], item["size"], item["opacity"]) == ("assets/Logo.png", 20, 1)
    assert item["shadow_opacity"] == 0  # images of older projects look as before
    project["images"]["items"] = [item | {"shadow_opacity": 0.6, "shadow_x": -20}]
    assert client.put(url, json=project).status_code == 200
    assert client.get(url).json() == project
    project["images"]["items"] = [{"src": "../secret.png"}]
    assert client.put(url, json=project).status_code == 422

    del project["images"]
    (studio.store.folder(project_id) / "studio.json").write_text(json.dumps(project))
    assert client.get(url).json()["images"]["items"] == []


@pytest.mark.parametrize("font", ["builtin/../x", "builtin/", "../x.ttf", "//host/x.ttf"])
def test_fonts_come_from_the_project_or_the_app(client, project_id, font):
    url = f"/api/projects/{project_id}"
    project = client.get(url).json()
    project["text"]["items"][0]["style"]["font"] = font
    assert client.put(url, json=project).status_code == 422


def test_saving_works_while_the_project_is_read(project_id, studio):
    project = studio.store.load(project_id)
    with ThreadPoolExecutor(4) as pool:
        reads = [pool.submit(studio.store.load, project_id) for _ in range(300)]
        for _ in range(60):
            studio.store.save(project_id, project)
        assert all(read.result() == project for read in reads)


def test_duplicate_has_its_own_media(client, project_id, studio):
    with_song(client, project_id, b"music")
    copy_id = client.post(f"/api/projects/{project_id}/duplicate").json()["id"]
    copy = client.get(f"/api/projects/{copy_id}").json()
    assert copy["title"] == "Mein Söng! copy"
    assert studio.store.file(copy_id, copy["audio"]).read_bytes() == b"music"


def test_damaged_project_is_listed_and_does_not_hide_the_others(client, studio, project_id):
    other = client.post("/api/projects", json={"title": "Kaputt"}).json()["id"]
    (studio.store.root / other / "studio.json").write_text("{")
    listed = {p["id"]: p["error"] for p in client.get("/api/projects").json()}
    assert listed[project_id] is None
    assert "is damaged" in listed[other]


def test_uploads_check_the_type_and_never_overwrite(client, project_id):
    url = f"/api/projects/{project_id}/upload"
    assert client.put(f"{url}/audio", params={"name": "a.exe"}, content=b"x").status_code == 400
    assert client.put(f"{url}/audio", params={"name": "a.wav"}, content=b"").status_code == 400
    names = [
        client.put(f"{url}/background", params={"name": "../Bild ä.PNG"}, content=b"x").json()[
            "path"
        ]
        for _ in range(2)
    ]
    assert names == ["assets/Bild-ae.png", "assets/Bild-ae-2.png"]


def test_only_project_media_can_be_read(client, project_id, studio):
    (studio.store.root / "secret.txt").write_text("x")
    base = f"/api/projects/{project_id}/files"
    for path in ("studio.json", "..%2Fsecret.txt", "assets%2F..%2F..%2Fsecret.txt"):
        assert client.get(f"{base}/{path}").status_code in (400, 404)


def test_chunks_can_append_and_patch_but_not_leave_gaps(client, project_id, tmp_path):
    assert client.post(f"/api/projects/{project_id}/exports").status_code == 400
    with_song(client, project_id)
    export_id = client.post(f"/api/projects/{project_id}/exports").json()["id"]
    url = f"/api/exports/{export_id}/chunk"
    assert client.put(url, params={"position": 0}, content=b"abcd").status_code == 200
    assert client.put(url, params={"position": 4}, content=b"ef").status_code == 200
    assert client.put(url, params={"position": 1}, content=b"X").status_code == 200
    assert client.put(url, params={"position": 99}, content=b"X").status_code == 400
    assert client.put("/api/exports/nope/chunk", params={"position": 0}).status_code == 404
    assert (tmp_path / "work" / f"{export_id}.mp4").read_bytes() == b"aXcdef"


def test_failed_mux_leaves_no_video(client, project_id, studio, mocker):
    with_song(client, project_id)
    mocker.patch(
        "clipweaver.studio.media.subprocess.run",
        return_value=mocker.Mock(returncode=1, stderr="boom"),
    )
    export_id = client.post(f"/api/projects/{project_id}/exports").json()["id"]
    response = client.post(f"/api/exports/{export_id}/finish")
    assert response.status_code == 400
    assert "boom" in response.json()["detail"]
    assert client.get(f"/api/projects/{project_id}/exports").json() == []


def test_mux_copies_video(tmp_path):
    command = build_mux_command("ffmpeg", tmp_path / "v", tmp_path / "a", tmp_path / "o", 192)
    assert command[command.index("-c:v") + 1] == "copy"
    assert command[command.index("-b:a") + 1] == "192k"


@needs_ffmpeg
def test_mastering_reaches_the_target_and_is_reused(client, project_id, tmp_path, studio):
    with_song(client, project_id, tone(tmp_path))
    url = f"/api/projects/{project_id}"
    report = client.post(f"{url}/master").json()
    assert report["after"]["integrated"] == pytest.approx(-14, abs=1)
    assert client.get(f"{url}/files/{report['wav']}").status_code == 200
    wav = studio.store.file(project_id, report["wav"])
    created = wav.stat().st_mtime_ns
    assert client.post(f"{url}/master").json() == report
    assert wav.stat().st_mtime_ns == created
    info = client.get(f"{url}/song", params={"fps": 25}).json()
    assert info["frameCount"] == 75
    data = client.get(f"{url}/analysis", params={"fps": 25}).content
    assert len(data) == 75 * info["layout"]["stride"] * 4


def test_lyrics_with_and_without_times():
    lines, synced = timed_lines("[00:01.50] eins\n[00:20.00] zwei", 30)
    assert synced
    assert [(x["start"], x["end"], x["text"]) for x in lines] == [
        (1.5, 9.5, "eins"),
        (20, 28, "zwei"),
    ]
    lines, synced = timed_lines("[Verse]\neins\nzwei", 30)
    assert not synced
    assert [x["text"] for x in lines] == ["eins", "zwei"]
    assert lines[-1]["end"] == pytest.approx(30)
    assert timed_lines("", 30) == ([], False)


def test_subtitle_formats_become_lrc(tmp_path, mocker):
    srt = "1\n00:00:01,500 --> 00:00:03,000\n<i>eins</i>\nweiter\n\n2\n00:01:05,000 --> 00:01:06,000\nzwei"
    assert import_lyrics("a.srt", srt) == "[00:01.50] eins weiter\n[01:05.00] zwei"
    fragments = {
        "fragments": [{"begin": "2.0", "end": "3", "lines": ["eins"]}, {"begin": "3", "lines": []}]
    }
    assert import_lyrics("map.json", json.dumps(fragments)) == "[00:02.00] eins"

    mocker.patch("clipweaver.make_ass.ffprobe_duration_seconds", return_value=30.0)
    (tmp_path / "a.wav").touch()
    (tmp_path / "t.txt").write_text("[00:01.50] eins {x}, zwei", encoding="utf-8")
    generate_ass(tmp_path / "a.wav", tmp_path / "t.txt", tmp_path / "o.ass")
    ass = (tmp_path / "o.ass").read_text(encoding="utf-8")
    assert import_lyrics("o.ass", ass) == "[00:01.50] eins {x}, zwei"


def test_import_of_a_command_line_config(client, studio, tmp_path):
    folder = studio.store.root / "Altes Lied"
    folder.mkdir(parents=True)
    (folder / "bild.png").write_bytes(b"png")
    (folder / "song.wav").write_bytes(b"wav")
    old = {
        "background_image": "bild.png",
        "audio": "song.wav",
        "overlay_text": {
            "text": "{filename}",
            "font": "fehlt.ttf",
            "fontsize": 72,
            "color": "#8A2A2A",
            "position": "(w-text_w)/2:20",
            "effects": {"box_color": "black@0.4", "shadow_x": 3},
        },
        "spectrum": {"mode": "waves", "waves_color": "red", "waves_width": 640, "waves_height": 72},
        "output": {"path": "x.mp4", "fps": 25, "bitrate": "4000k"},
        "mastering": {"compressor": {"threshold": "-10dB"}, "limiter": {"hold": 40}},
    }
    (folder / "project.json").write_text(json.dumps(old))
    assert client.get("/api/configs").json() == [str(folder / "project.json")]

    result = client.post("/api/projects/import", json={"path": str(folder / "project.json")}).json()
    project = client.get(f"/api/projects/{result['id']}").json()
    assert len(result["warnings"]) == 1 and "fehlt.ttf" in result["warnings"][0]
    assert (project["title"], project["canvas"]["fps"]) == ("Altes Lied", 25)
    assert studio.store.file(result["id"], project["audio"]).read_bytes() == b"wav"
    text = project["text"]["items"][0]
    style = text["style"]
    assert (text["content"], style["size"], style["color"]) == ("{title}", 10, "#8a2a2a")
    assert style["x"] == 0.5 and style["y"] < 0.12
    assert style["box"] and style["box_opacity"] == 0.4
    look = project["visualizer"]
    assert (look["style"], look["color"], look["width"], look["y"]) == (
        "line",
        "#ff0000",
        0.5,
        0.95,
    )
    assert project["export"]["video_mbit"] == 4
    mastering = project["mastering"]
    assert mastering["enabled"] and not mastering["eq"]["enabled"]
    assert (mastering["compressor"]["threshold"], mastering["limiter"]["release"]) == (-10, 40)
    assert json.loads((folder / "project.json").read_text()) == old


def test_visualizer_of_an_older_project_keeps_its_look():
    old = {
        "enabled": True,
        "style": "mirror",
        "color": "#112233",
        "color_end": "#445566",
        "opacity": 0.5,
        "x": 0.5,
        "y": 0.5,
        "width": 1,
        "height": 0.4,
        "thickness": 0.3,
        "gain": 2,
    }
    look = Project.model_validate({"title": "Old", "visualizer": old}).visualizer
    assert look.model_dump() | old == look.model_dump()
    assert (look.shape, look.bars, look.low, look.high) == ("flat", 64, 40, 16000)
    assert (look.fall, look.peak_hold, look.segments, look.glow, look.color_mid) == (
        0,
        0,
        0,
        0,
        None,
    )


@pytest.mark.parametrize(
    "change",
    [{"style": "stars"}, {"bars": 129}, {"low": 1500}, {"high": 1000}, {"color_mid": "red"}],
)
def test_rejects_a_visualizer_that_cannot_be_drawn(change):
    with pytest.raises(ValueError, match=next(iter(change))):
        Project.model_validate({"title": "Song", "visualizer": change})


def test_position_expressions_cannot_run_code():
    assert _center("0:520", 1280, 200) == (0.5, pytest.approx(620 / 720))
    assert _center("(W-w)/2:(H-h)", 700, 100) == (0.5, pytest.approx(670 / 720))
    assert _center("__import__('os'):exit()", 100, 50) == _center(
        "(w-text_w)/2:(h-text_h)-40", 100, 50
    )


def test_settings_keep_unknown_values_and_check_folders(client, studio, tmp_path):
    values = client.get("/api/settings").json()["values"]
    assert client.put("/api/settings", json=values | {"ttf_fonts_dir": "nope"}).status_code == 400
    (tmp_path / "covers").mkdir()
    (tmp_path / "covers" / "B.jpg").write_bytes(b"jpg")
    (tmp_path / "covers" / "notes.txt").write_text("x")
    new = values | {"cover_images_dir": str(tmp_path / "covers"), "studio_ai_limit_usd": 3}
    assert client.put("/api/settings", json=new).status_code == 200
    assert json.loads(studio.config_path.read_text())["other"] == 1
    assert studio.budget.max_cost == 3
    assert client.get("/api/shared/background").json() == ["B.jpg"]
    assert client.get("/api/shared/image").json() == ["B.jpg"]

    project_id = client.post("/api/projects", json={"title": "x"}).json()["id"]
    url = f"/api/projects/{project_id}/shared"
    copied = client.post(url, json={"kind": "background", "name": "B.jpg"}).json()["path"]
    assert studio.store.file(project_id, copied).read_bytes() == b"jpg"
    outside = {"kind": "background", "name": "../home/config.json"}
    assert client.post(url, json=outside).status_code == 400


def test_settings_tell_whether_ffmpeg_is_set_up(client, studio, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    settings = client.get("/api/settings").json()
    assert not settings["ffmpegFound"]

    program = tmp_path / "my tools" / "ffmpeg.exe"
    program.parent.mkdir()
    program.write_bytes(b"")
    program.chmod(0o755)
    # Windows copies paths with quotes.
    new = settings["values"] | {"ffmpeg": f'"{program}"'}
    saved = client.put("/api/settings", json=new).json()
    assert saved["ffmpegFound"]
    assert saved["values"]["ffmpeg"] == str(program)
    assert studio.media.ffmpeg == str(program)


def test_effect_library(client, studio):
    effect = {
        "id": "x",
        "name": "Mein Effekt",
        "type": "fullscreen",
        "blend": "screen",
        "historySeconds": 0,
        "palette": ["#000000"] * 5,
        "params": {},
        "shader": "vec4 effect(...)",
    }
    first = client.post("/api/effects", json=effect).json()
    second = client.post("/api/effects", json=first | {"prompt": "Wunsch"}).json()
    assert first["effect"]["id"] != second["effect"]["id"]
    assert client.post("/api/effects", json={"name": "kaputt"}).status_code == 400
    client.delete(f"/api/effects/{first['effect']['id']}")
    assert [entry["prompt"] for entry in client.get("/api/effects").json()] == ["Wunsch"]


def test_effect_can_be_written_changed_and_reviewed(client, studio, mocker):
    reply = {"comment": "ok", "effect": raw_effect()}
    fake = FakeClient(
        {"directions": ["A", "B", "C"]}, reply, {"comment": "gut", "effect": None}, reply
    )
    mocker.patch.object(studio.providers, "model", return_value=ClaudeModel(fake))
    body = {"wish": "Regen", "count": 2}
    assert client.post("/api/ai/directions", json=body).json() == {"directions": ["A", "B"]}
    written = client.post("/api/ai/effects", json={"wish": "Regen"}).json()
    assert written["cost"] == pytest.approx(0.1)
    Effect.model_validate(written["effect"])
    url = f"/api/ai/effects/{written['session']}/review"
    assert client.post(url, json={"stills": [], "findings": []}).json()["effect"] is None
    changed = {"wish": "wärmer", "effect": written["effect"]}
    assert client.post("/api/ai/effects", json=changed).status_code == 200
    assert "wärmer" in fake.requests[-1]["messages"][0]["content"]
    assert studio.budget.spent() == pytest.approx(0.4)

    studio.budget.max_cost = ClaudeModel.reserve
    assert client.post("/api/ai/effects", json={"wish": "Regen"}).status_code == 402


def test_missing_access_is_explained(client, studio, mocker):
    mocker.patch.object(studio.providers, "check", side_effect=AccessError("kein Zugang"))
    status = client.get("/api/ai").json()
    assert (status["ready"], status["message"]) == (False, "kein Zugang")
    assert client.post("/api/ai/effects", json={"wish": "Regen"}).status_code == 409


def test_new_project_is_valid():
    project = Project(title="x")
    assert Project.model_validate(project.model_dump()) == project
    assert not project.mastering_config().enabled


@pytest.mark.parametrize("path", ["\\\\server\\share\\x", "//server/share/x"])
def test_network_paths_are_never_opened(client, tmp_path, path):
    config = tmp_path / "fremd.json"
    names = {"background_image": ".png", "audio": ".wav", "lyrics": ".txt"}
    data = {key: path + suffix for key, suffix in names.items()}
    config.write_text(json.dumps(data | {"overlay_text": {"text": "x", "font": path + ".ttf"}}))
    warnings = client.post("/api/projects/import", json={"path": str(config)}).json()["warnings"]
    assert sum("Network path" in warning for warning in warnings) == 4
    for program in (path + ".exe", f'"{path}.exe"'):
        assert client.put("/api/settings", json={"ffmpeg": program}).status_code == 400


def test_import_reads_lyrics_only_from_lyrics_files(client, tmp_path):
    (tmp_path / "secret.key").write_text("geheim")
    config = tmp_path / "fremd.json"
    config.write_text(json.dumps({"audio": "x.wav", "lyrics": "secret.key"}))
    result = client.post("/api/projects/import", json={"path": str(config)}).json()
    assert any("file type" in warning for warning in result["warnings"])
    assert client.get(f"/api/projects/{result['id']}").json()["lyrics"]["text"] == ""


def test_old_single_picture_becomes_a_clip(client, studio, project_id):
    url = f"/api/projects/{project_id}"
    file = studio.store.folder(project_id) / "studio.json"
    data = json.loads(file.read_text("utf-8"))
    del data["background"]["clips"], data["background"]["transition"]
    file.write_text(
        json.dumps(data | {"background": data["background"] | {"image": "assets/a.png"}})
    )
    project = client.get(url).json()
    assert project["background"]["clips"] == [{"src": "assets/a.png", "duration": None}]
    project["background"]["clips"].append({"src": "assets/b.mp4", "duration": 4.5})
    assert client.put(url, json=project).status_code == 200
    assert "image" not in json.loads(file.read_text("utf-8"))["background"]


def test_mastering_profiles_can_be_saved_and_removed(client, studio):
    url = "/api/mastering/profiles"
    built_in = client.get(url).json()
    assert len(built_in) >= 5 and all(profile["built_in"] for profile in built_in)
    settings = built_in[1]["settings"] | {"enabled": True, "highpass": 33}
    own = client.post(url, json={"name": "Mein Klang", "settings": settings}).json()
    assert own["settings"]["highpass"] == 33 and "enabled" not in own["settings"]
    again = {"name": "mein klang", "settings": settings | {"highpass": 44}}
    assert client.post(url, json=again).json()["id"] == own["id"]
    assert [p["settings"]["highpass"] for p in client.get(url).json() if not p["built_in"]] == [44]
    assert client.post(url, json=again | {"name": built_in[0]["name"]}).status_code == 400
    broken = settings | {"compressor": {"ratio": 0.1}}
    assert client.post(url, json={"name": "x", "settings": broken}).status_code == 422
    assert client.delete(f"{url}/{built_in[0]['id']}").status_code == 400
    client.delete(f"{url}/{own['id']}")
    assert client.get(url).json() == built_in


@needs_ffmpeg
def test_every_built_in_profile_reaches_its_loudness(client, studio, project_id, tmp_path):
    project = with_song(client, project_id, tone(tmp_path, 5))
    for profile in client.get("/api/mastering/profiles").json():
        client.put(f"/api/projects/{project_id}", json=project | {"mastering": profile["settings"]})
        after = client.post(f"/api/projects/{project_id}/master").json()["after"]
        assert abs(after["integrated"] - profile["settings"]["loudnorm"]["I"]) < 1.5, profile[
            "name"
        ]
