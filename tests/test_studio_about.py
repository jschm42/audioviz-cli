from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from fastapi.testclient import TestClient

from clipweaver import __version__
from clipweaver.studio import about
from clipweaver.studio.server import create_app
from clipweaver.studio.settings import Studio

PROJECT = tomllib.loads(
    (Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8")
)["project"]


def test_version_and_packages_match_the_project_file() -> None:
    assert __version__ == PROJECT["version"]
    needed = [*PROJECT["dependencies"], *sum(PROJECT["optional-dependencies"].values(), [])]
    assert sorted(about.PACKAGES) == sorted(re.split(r"[^\w-]", entry)[0] for entry in needed)


def test_about_names_the_license_of_every_package(tmp_path: Path) -> None:
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"project_root_dir": str(tmp_path)}), encoding="utf-8")
    client = TestClient(create_app(Studio(config), tmp_path), base_url="http://127.0.0.1:8765")
    answer = client.get("/api/about").json()
    assert answer["version"] == __version__
    packages = {entry["name"]: entry for entry in answer["packages"]}
    assert packages["fastapi"]["license"] == "MIT"
    for entry in packages.values():
        assert entry["version"]
        assert 0 < len(entry["license"]) < 60
        assert entry["url"].startswith("https://")


def test_missing_optional_packages_are_left_out(monkeypatch) -> None:
    monkeypatch.setattr(about, "PACKAGES", ("fastapi", "not-installed-here"))
    assert [entry.name for entry in about.about().packages] == ["fastapi"]
