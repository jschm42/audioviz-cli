"""Project profiles: saved projects without their song, from which new ones start."""

from __future__ import annotations

import shutil
import threading
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from clipweaver.studio.projects import (
    Lyrics,
    Project,
    ProjectError,
    ProjectStore,
    YouTube,
    move_to_trash,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

PROJECT_PROFILES_DIR = ".profiles"


class ProjectProfileBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=60)
    project: str

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The profile needs a name.")
        return value.strip()


class ProjectProfile(BaseModel):
    id: str
    name: str


def _without_song(project: Project) -> Project:
    """Lyrics, their offset, the file name, the Shorts and its texts for platforms too."""
    empty = Lyrics()
    lyrics = project.lyrics.model_copy(update={"text": empty.text, "offset": empty.offset})
    export = project.export.model_copy(update={"filename": "", "shorts": []})
    old = project.publishing.youtube
    youtube = YouTube(lyrics=old.lyrics, rights=old.rights)
    publishing = project.publishing.model_copy(update={"about": "", "youtube": youtube})
    changes = {"audio": None, "lyrics": lyrics, "export": export, "publishing": publishing}
    return project.model_copy(update=changes)


def _media(value: Any) -> Iterator[str]:
    """All files that a dumped project names, wherever they are in it."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("src", "font") and isinstance(item, str) and item.startswith("assets/"):
                yield item
            else:
                yield from _media(item)
    elif isinstance(value, list):
        for item in value:
            yield from _media(item)


def _copy(files: Iterable[Path], folder: Path) -> None:
    for file in files:
        shutil.copy2(file, folder / "assets")


class ProjectProfiles:
    def __init__(self, projects: ProjectStore) -> None:
        self._projects = projects
        # A profile is stored like a project, with its name as the title.
        self._store = ProjectStore(projects.root / PROJECT_PROFILES_DIR)
        self._lock = threading.Lock()

    def list(self) -> list[ProjectProfile]:
        profiles = []
        for entry in self._store.list():
            if entry["error"]:
                print(f"Skipping unreadable project profile: {entry['error']}")
                continue
            profiles.append(ProjectProfile(id=entry["id"], name=entry["title"]))
        return sorted(profiles, key=lambda profile: profile.name.casefold())

    def save(self, body: ProjectProfileBody) -> ProjectProfile:
        """Replaces a profile with the same name."""
        project = _without_song(self._projects.load(body.project))
        project.title = body.name
        # Only what is used: the folder also holds the song and files that were replaced.
        used = set(_media(project.model_dump()))
        files = [self._projects.file(body.project, path) for path in used]
        with self._lock:
            same = [p for p in self.list() if p.name.casefold() == body.name.casefold()]
            profile_id = self._store.create(project)
            try:
                _copy(files, self._store.folder(profile_id))
            except OSError as exc:
                self._trash(profile_id)
                raise ProjectError(f"The profile could not be saved: {exc}") from exc
            # Last, so that the old profile is still there if something fails.
            for old in same:
                self._trash(old.id)
        return ProjectProfile(id=profile_id, name=body.name)

    def create_project(self, profile_id: str, title: str) -> str:
        with self._lock:
            project = self._store.load(profile_id)
            project.title = title
            assets = self._store.folder(profile_id) / "assets"
            project_id = self._projects.create(project)
            _copy(assets.iterdir(), self._projects.folder(project_id))
            return project_id

    def remove(self, profile_id: str) -> None:
        with self._lock:
            self._trash(profile_id)

    def _trash(self, profile_id: str) -> None:
        move_to_trash(self._store.folder(profile_id), self._projects.root)
