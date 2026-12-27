import json
import subprocess

import pytest

from clipweaver.studio.lyrics import import_lyrics, to_srt
from clipweaver.studio.media import build_mux_command
from tests.test_studio import (  # noqa: F401 - fixtures
    client,
    needs_ffmpeg,
    project_id,
    studio,
    tone,
    with_song,
)

LINES = [
    {"start": 1.0, "end": 3.0, "text": "one"},
    {"start": 3.0, "end": 5.5, "text": "two"},
    {"start": 3700.0, "end": 3701.5, "text": "late"},
]


@pytest.fixture
def exported(client, project_id, tmp_path):  # noqa: F811
    """Exports a video whose picture FFmpeg draws instead of the browser."""
    url = f"/api/projects/{project_id}"
    project = with_song(client, project_id, tone(tmp_path, 6))
    project["lyrics"] |= {"text": "[00:01.00] one\n[00:03.00] two", "offset": 0.5}
    project["lyrics"]["enabled"] = False

    def export(seconds, body=None, srt=True):
        project["export"]["srt"] = srt
        assert client.put(url, json=project).status_code == 200
        video = tmp_path / "picture.mp4"
        source = f"color=size=128x128:rate=30:duration={seconds}"
        command = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", source, str(video)]
        subprocess.run(command, check=True)
        export_id = client.post(f"{url}/exports", json=body).json()["id"]
        chunk = f"/api/exports/{export_id}/chunk"
        client.put(chunk, params={"position": 0}, content=video.read_bytes())
        answer = client.post(f"/api/exports/{export_id}/finish")
        assert answer.status_code == 200, answer.text
        return answer.json()

    return export


def lengths(path):
    command = ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration"]
    result = subprocess.run([*command, "-of", "json", path], capture_output=True, check=True)
    streams = json.loads(result.stdout)["streams"]
    return {stream["codec_type"]: float(stream["duration"]) for stream in streams}


def test_srt_of_the_whole_song_can_be_read_again():
    srt = to_srt(LINES, 0.25, 0, 4000)
    assert srt.startswith("1\n00:00:01,250 --> 00:00:03,250\none\n\n2\n")
    assert "3\n01:01:40,250 --> 01:01:41,750\nlate\n" in srt
    assert import_lyrics("a.srt", srt).startswith("[00:01.25] one\n[00:03.25] two\n")


def test_srt_of_a_part_starts_at_zero_and_ends_with_it():
    assert to_srt(LINES, 0, 2, 4) == (
        "1\n00:00:00,000 --> 00:00:01,000\none\n\n2\n00:00:01,000 --> 00:00:02,000\ntwo\n"
    )
    assert to_srt(LINES, 0, 2.95, 4).count("-->") == 1  # the rest of the first line is too short
    assert to_srt(LINES, 0, 10, 20) == ""


def test_only_a_part_cuts_the_sound(tmp_path):
    paths = (tmp_path / "v", tmp_path / "a", tmp_path / "o")
    assert "-af" not in build_mux_command("ffmpeg", *paths, 192)
    command = build_mux_command("ffmpeg", *paths, 192, (12.5, 20))
    assert "atrim=start=12.500000:duration=20.000000" in command[command.index("-af") + 1]


@needs_ffmpeg
def test_short_has_its_part_of_song_and_lyrics(client, project_id, exported):  # noqa: F811
    result = exported(2, {"short": {"number": 1, "start": 2, "seconds": 2}})
    assert result["name"] == "Mein-Soeng-short-1.mp4"
    assert lengths(result["path"]) == pytest.approx({"video": 2, "audio": 2}, abs=0.05)
    url = f"/api/projects/{project_id}"
    (entry,) = client.get(f"{url}/exports").json()
    assert entry["srt"] == "Mein-Soeng-short-1.srt"
    # Lines at 1.5 and 3.5 with the offset; the Short shows 2 to 4.
    assert client.get(f"{url}/files/exports/{entry['srt']}").text.split("\n")[1::4] == [
        "00:00:00,000 --> 00:00:01,500",
        "00:00:01,500 --> 00:00:02,000",
    ]
    client.delete(f"{url}/exports/{entry['name']}")
    assert client.get(f"{url}/files/exports/{entry['srt']}").status_code == 400


@needs_ffmpeg
@pytest.mark.parametrize("body", [None, {"short": {"number": 1, "start": 2, "seconds": 2}}])
def test_exported_sound_has_48_khz(exported, body):
    path = exported(2 if body else 6, body)["path"]
    command = ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries"]
    command += ["stream=sample_rate", "-of", "csv=p=0", path]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "48000"


@needs_ffmpeg
def test_srt_is_only_saved_on_request(client, project_id, exported):  # noqa: F811
    exported(6, srt=False)
    (entry,) = client.get(f"/api/projects/{project_id}/exports").json()
    assert entry["srt"] is None
    exported(6)
    newest = client.get(f"/api/projects/{project_id}/exports").json()[0]
    assert (newest["name"], newest["srt"]) == ("Mein-Soeng-2.mp4", "Mein-Soeng-2.srt")


@pytest.mark.parametrize(
    "short",
    [
        {"number": 1, "start": -1, "seconds": 5},
        {"number": 1, "start": 0, "seconds": 181},
        {"number": "../x", "start": 0, "seconds": 5},
    ],
)
def test_wrong_shorts_are_refused(client, project_id, short):  # noqa: F811
    with_song(client, project_id)
    answer = client.post(f"/api/projects/{project_id}/exports", json={"short": short})
    assert answer.status_code == 422


def test_older_projects_have_no_shorts(client, project_id, studio):  # noqa: F811
    file = studio.store.folder(project_id) / "studio.json"
    stored = json.loads(file.read_text(encoding="utf-8"))
    del stored["export"]["shorts"], stored["export"]["srt"]
    file.write_text(json.dumps(stored), encoding="utf-8")
    export = client.get(f"/api/projects/{project_id}").json()["export"]
    assert (export["shorts"], export["srt"]) == ([], False)
