import pytest

from tests.test_studio import client, project_id, studio, with_song  # noqa: F401 - fixtures

URL = "/api/profiles"


@pytest.fixture
def styled(client, project_id):  # noqa: F811
    """A project with a song, media that is used and a picture that is not."""
    url = f"/api/projects/{project_id}"
    project = with_song(client, project_id, b"music")

    def upload(kind, name):
        answer = client.put(f"{url}/upload/{kind}", params={"name": name}, content=name.encode())
        return answer.json()["path"]

    upload("background", "unused.png")
    project["background"]["clips"] = [{"src": upload("background", "b.png"), "duration": 4}]
    project["images"]["items"] = [{"src": upload("image", "logo.png")}]
    project["text"]["items"][0]["style"]["font"] = upload("font", "own.ttf")
    project["lyrics"] |= {"text": "[00:01.00] Hallo", "offset": 2, "fade": 1.5}
    project["lyrics"]["style"]["font"] = "builtin/cinzel"
    project["canvas"] = {"width": 1080, "height": 1920, "fps": 60}
    project["export"] |= {"filename": "my-song", "video_mbit": 20, "srt": True}
    project["export"]["shorts"] = [{"start": 5, "seconds": 20}]
    project["rights"] = {"copyright": "© Me", "license": "CC BY 4.0", "ai": "created"}
    project["mastering"]["loudnorm"]["I"] = -10
    assert client.put(url, json=project).status_code == 200
    return client.get(url).json()


def test_new_project_takes_everything_but_the_song(client, studio, project_id, styled):  # noqa: F811
    profile = client.post(URL, json={"name": " Reel ", "project": project_id}).json()
    assert client.get(URL).json() == [profile]
    assert profile["name"] == "Reel"
    # The profile does not need the project it was made from.
    client.delete(f"/api/projects/{project_id}")
    body = {"title": "Neu", "profile": profile["id"]}
    new_id = client.post("/api/projects", json=body).json()["id"]

    expected = styled | {"title": "Neu", "audio": None}
    expected["lyrics"] |= {"text": "", "offset": 0}
    expected["export"] |= {"filename": "", "shorts": []}
    assert client.get(f"/api/projects/{new_id}").json() == expected
    assets = studio.store.folder(new_id) / "assets"
    names = ("b.png", "logo.png", "own.ttf")
    assert {f.name: f.read_bytes() for f in assets.iterdir()} == {n: n.encode() for n in names}
    assert [project["id"] for project in client.get("/api/projects").json()] == [new_id]


def test_same_name_replaces_and_delete_keeps_the_files(client, studio, project_id, styled):  # noqa: F811
    client.post(URL, json={"name": "Reel", "project": project_id})
    client.put(f"/api/projects/{project_id}", json=styled | {"effect_opacity": 0.5})
    second = client.post(URL, json={"name": "reel", "project": project_id}).json()
    assert client.get(URL).json() == [second]
    new = client.post("/api/projects", json={"title": "x", "profile": second["id"]}).json()["id"]
    assert client.get(f"/api/projects/{new}").json()["effect_opacity"] == 0.5

    assert client.delete(f"{URL}/{second['id']}").status_code == 200
    assert client.get(URL).json() == []
    assert len(list(studio.store.root.glob(".trash/*/assets/logo.png"))) == 2


def test_failed_saving_keeps_the_old_profile(client, studio, project_id, styled):  # noqa: F811
    old = client.post(URL, json={"name": "Reel", "project": project_id}).json()
    studio.store.file(project_id, "assets/logo.png").unlink()
    answer = client.post(URL, json={"name": "Reel", "project": project_id})
    assert answer.status_code == 400
    assert "logo.png" in answer.text
    assert client.get(URL).json() == [old]


def test_profiles_refuse_wrong_names_and_ids(client, project_id):  # noqa: F811
    assert client.post(URL, json={"name": "  ", "project": project_id}).status_code == 422
    for wrong in ("nope", "../x"):
        assert client.post(URL, json={"name": "x", "project": wrong}).status_code == 400
        body = {"title": "x", "profile": wrong}
        assert client.post("/api/projects", json=body).status_code == 400
    assert client.delete(f"{URL}/nope").status_code == 400
