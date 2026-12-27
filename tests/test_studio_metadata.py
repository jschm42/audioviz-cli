import json
import subprocess
from xml.etree import ElementTree

import pytest

from clipweaver.studio.media import Media
from clipweaver.studio.metadata import XMP_BOX, mp4_tags, xmp_box
from clipweaver.studio.projects import Rights
from tests.test_studio import (  # noqa: F401 - fixtures
    client,
    needs_ffmpeg,
    project_id,
    studio,
    tone,
)

SOURCE = "{http://iptc.org/std/Iptc4xmpExt/2008-02-29/}DigitalSourceType"
RIGHTS = Rights(copyright="© 2026 Jörg & <Co>", license="CC BY 4.0", ai="created")


def boxes(data):
    """The boxes of an MP4 file, which have to fill it exactly."""
    found, position = [], 0
    while position < len(data):
        size = int.from_bytes(data[position : position + 4], "big")
        assert size >= 8
        found.append((data[position + 4 : position + 8], data[position + 8 : position + size]))
        position += size
    assert position == len(data)
    return found


def xmp(data):
    ((_, content),) = [box for box in boxes(data) if box[0] == b"uuid"]
    assert content[:16] == XMP_BOX.bytes
    return ElementTree.fromstring(content[16:].decode())  # noqa: S314 - our own file


@pytest.mark.parametrize(
    ("ai", "term"),
    [("created", "trainedAlgorithmicMedia"), ("edited", "compositeWithTrainedAlgorithmicMedia")],
)
def test_ai_note_is_machine_readable(ai, term):
    source = xmp(xmp_box(Rights(ai=ai))).find(f".//{SOURCE}").text
    assert source == f"http://cv.iptc.org/newscodes/digitalsourcetype/{term}"


def test_nothing_is_written_without_details():
    assert (mp4_tags(Rights()), xmp_box(Rights())) == ({}, b"")
    assert xmp(xmp_box(Rights(copyright="Me"))).find(f".//{SOURCE}") is None


def test_control_characters_do_no_harm():
    rights = Rights(copyright="a\x00b\tc", license="\n")
    assert mp4_tags(rights) == {"copyright": "a b c"}
    assert "a b c" in xmp(xmp_box(rights)).itertext()


@needs_ffmpeg
@pytest.mark.parametrize("part", [None, (0.5, 1)])
def test_finished_video_has_tags_and_xmp(tmp_path, part):
    song, video, output = (tmp_path / name for name in ("song.wav", "v.mp4", "out.mp4"))
    song.write_bytes(tone(tmp_path, 2))
    source = "color=size=128x128:rate=30:duration=1"
    command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, str(video)]
    subprocess.run(command, check=True)
    Media("ffmpeg").mux(video, song, output, 192, part, RIGHTS)

    probe = ["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(output)]
    result = subprocess.run(probe, capture_output=True, check=True)
    tags = json.loads(result.stdout)["format"]["tags"]
    assert tags["copyright"] == RIGHTS.copyright
    assert tags["comment"] == "Created by AI. License: CC BY 4.0"
    texts = set(xmp(output.read_bytes()).itertext())
    assert {RIGHTS.copyright, "CC BY 4.0", "Created by AI"} <= texts
    # The whole file can still be decoded.
    check = ["ffmpeg", "-v", "error", "-i", str(output), "-f", "null", "-"]
    assert subprocess.run(check, capture_output=True, check=True).stderr == b""


def test_older_projects_have_no_rights(client, project_id, studio):  # noqa: F811
    file = studio.store.folder(project_id) / "studio.json"
    stored = json.loads(file.read_text(encoding="utf-8"))
    del stored["rights"]
    file.write_text(json.dumps(stored), encoding="utf-8")
    rights = client.get(f"/api/projects/{project_id}").json()["rights"]
    assert rights == {"copyright": "", "license": "", "ai": "none"}
