import json

import pytest

from clipweaver.studio.models import ClaudeModel
from clipweaver.studio.publishing import _fitting_tags
from tests.test_studio import client, project_id, studio  # noqa: F401 - fixtures
from tests.test_studio_ai import FakeClient

URL = "/api/ai/publishing/youtube"
NOTES = {"title": "Nachtfahrt", "artist": "Jo", "about": "Synth-Pop", "language": "German"}
REPLY = {
    "title": "Jo - Nachtfahrt",
    "description": "Ein Lied.\n\nFür die Nacht.",
    "tags": ["Jo", "synth pop"],
    "hashtags": ["#SynthPop"],
}


@pytest.fixture
def answer(client, studio, mocker):  # noqa: F811
    def ask(reply=None, **notes):
        fake = FakeClient(REPLY | (reply or {}))
        mocker.patch.object(studio.providers, "model", return_value=ClaudeModel(fake))
        return client.post(URL, json=NOTES | notes), fake

    return ask


def test_texts_are_written_from_the_notes_and_paid_for(answer, studio):  # noqa: F811
    response, fake = answer()
    assert response.json() == REPLY | {"tags": "Jo, synth pop", "hashtags": "#SynthPop"}
    content = fake.requests[0]["messages"][0]["content"]
    assert all(value in content for value in NOTES.values())
    assert studio.budget.calls()[0]["kind"] == "youtube"
    assert studio.budget.spent() == pytest.approx(0.1)


def test_texts_keep_the_limits_of_youtube(answer):
    reply = {
        "title": "Sehr <lang> " * 20,
        "description": "Wort " * 2000,
        "hashtags": ["#night drive", "Night Drive!", "a", "b", "c", "d", "e", "#"],
    }
    response, _ = answer(reply)
    texts = response.json()
    assert len(texts["title"]) <= 100
    assert texts["title"].endswith("Sehr…")
    assert "<" not in texts["title"]
    assert len(texts["description"]) <= 5000
    assert texts["hashtags"] == "#nightdrive #a #b #c #d"


def test_tags_are_clean_unique_and_fit():
    assert _fitting_tags(["#Pop", "pop", "a, b", "x", "", "y" * 101]) == ["Pop", "a b"]
    # Each counts 11 characters, 2 quotes and, after the first, a comma.
    assert len(_fitting_tags([f"tag {n:07d}" for n in range(100)])) == 35


def test_style_or_lyrics_are_enough(answer):
    response, fake = answer(about="", style="dark techno", lyrics="Stadt im Regen")
    assert response.status_code == 200
    content = fake.requests[0]["messages"][0]["content"]
    assert "Style of the music:\ndark techno" in content
    assert "Lyrics:\nStadt im Regen" in content
    assert "Notes:" not in content


def test_something_about_the_song_is_needed(client):  # noqa: F811
    response = client.post(URL, json=NOTES | {"about": " "})
    assert response.status_code == 422
    assert "use the lyrics" in response.text


def test_projects_from_before_the_style_do_not_send_lyrics(client, project_id, studio):  # noqa: F811
    file = studio.store.folder(project_id) / "studio.json"
    stored = json.loads(file.read_text(encoding="utf-8"))
    del stored["publishing"]["style"], stored["publishing"]["from_lyrics"]
    file.write_text(json.dumps(stored), encoding="utf-8")
    publishing = client.get(f"/api/projects/{project_id}").json()["publishing"]
    assert (publishing["style"], publishing["from_lyrics"]) == ("", False)


def test_older_projects_have_no_texts(client, project_id, studio):  # noqa: F811
    file = studio.store.folder(project_id) / "studio.json"
    stored = json.loads(file.read_text(encoding="utf-8"))
    del stored["publishing"]
    file.write_text(json.dumps(stored), encoding="utf-8")
    youtube = client.get(f"/api/projects/{project_id}").json()["publishing"]["youtube"]
    assert (youtube["title"], youtube["rights"], youtube["lyrics"]) == ("", True, False)


def test_profiles_keep_links_but_not_the_texts_of_the_song(client, project_id):  # noqa: F811
    url = f"/api/projects/{project_id}"
    project = client.get(url).json()
    project["publishing"] |= {"artist": "Jo", "about": "Synth-Pop", "links": "https://jo.example"}
    project["publishing"]["youtube"] |= {"title": "T", "tags": "a b", "lyrics": True}
    assert client.put(url, json=project).status_code == 200
    profile = client.post("/api/profiles", json={"name": "P", "project": project_id}).json()["id"]
    new = client.post("/api/projects", json={"title": "x", "profile": profile}).json()["id"]
    publishing = client.get(f"/api/projects/{new}").json()["publishing"]
    assert (publishing["artist"], publishing["links"]) == ("Jo", "https://jo.example")
    assert publishing["about"] == ""
    youtube = publishing["youtube"]
    assert (youtube["title"], youtube["tags"], youtube["lyrics"]) == ("", "", True)
