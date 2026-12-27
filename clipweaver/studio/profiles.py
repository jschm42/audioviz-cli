"""Mastering profiles: a few built-in ones and those the user saves."""

from __future__ import annotations

import re
import threading
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from clipweaver.studio.mastering import check_mastering, default_mastering
from clipweaver.studio.projects import (
    ProjectError,
    move_to_trash,
    slugify,
    unused_path,
    write_json,
)

if TYPE_CHECKING:
    from pathlib import Path

PROFILES_DIR = ".mastering"
# Whether a project uses mastering at all is not part of a profile.
_NOT_IN_PROFILES = ("enabled", "validate")


def _eq(*points: tuple[int, float]) -> dict[str, Any]:
    return {"enabled": True, "curve": [{"freq": freq, "gain": gain} for freq, gain in points]}


# Name, description and what differs from the defaults.
_BUILT_IN: list[tuple[str, str, dict[str, Any]]] = [
    ("Streaming", "For Spotify and YouTube: target −14 LUFS, hardly audible changes.", {}),
    (
        "Loud and dense",
        "For rock, metal and pop: target −9 LUFS, strong compressor.",
        {
            "highpass": 28,
            "compressor": {
                "mode": "acompressor",
                "threshold": -20,
                "ratio": 3,
                "attack": 12,
                "release": 120,
            },
            "loudnorm": {"I": -9, "LRA": 6},
        },
    ),
    (
        "Club",
        "For electronic music: target −8 LUFS, emphasized bass, clear treble.",
        {
            "highpass": 28,
            "compressor": {
                "mode": "acompressor",
                "threshold": -18,
                "ratio": 2.5,
                "attack": 20,
                "release": 90,
            },
            "eq": _eq((20, 0), (50, 2), (90, 1.5), (250, -1.5), (1000, 0), (10000, 1.5)),
            "loudnorm": {"I": -8, "LRA": 5},
        },
    ),
    (
        "Acoustic and dynamic",
        "For singer-songwriters, jazz and classical: target −16 LUFS, keeps the dynamics.",
        {
            "compressor": {"threshold": -14, "ratio": 1.3, "attack": 30, "release": 250},
            "loudnorm": {"I": -16, "LRA": 18},
        },
    ),
    (
        "Warm",
        "Fuller lows, softer highs. −14 LUFS.",
        {"eq": _eq((20, 0), (120, 1.5), (300, 1), (1500, 0), (5000, -1), (12000, -2))},
    ),
    (
        "Clear",
        "Less mud, more presence. −14 LUFS.",
        {"eq": _eq((20, 0), (120, 0), (300, -2), (1200, 0), (4000, 1.5), (12000, 2))},
    ),
    (
        "Lo-Fi",
        "Limited frequency range and noticeable compression. −14 LUFS.",
        {
            "highpass": 70,
            "lowpass": 9000,
            "compressor": {
                "mode": "acompressor",
                "threshold": -24,
                "ratio": 4,
                "attack": 8,
                "release": 200,
            },
            "loudnorm": {"LRA": 7},
        },
    ),
]


class ProfileBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    description: str = Field("", max_length=300)
    settings: dict[str, Any]

    @field_validator("name")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The profile needs a name.")
        return value.strip()

    @field_validator("settings")
    @classmethod
    def _is_mastering(cls, value: dict[str, Any]) -> dict[str, Any]:
        check_mastering(value)
        return {key: item for key, item in value.items() if key not in _NOT_IN_PROFILES}


class Profile(ProfileBody):
    id: str
    built_in: bool = False


def _built_in() -> list[Profile]:
    profiles = []
    for name, description, changes in _BUILT_IN:
        settings = default_mastering()
        for key, value in changes.items():
            settings[key] = settings[key] | value if isinstance(value, dict) else value
        profile_id = f"builtin-{slugify(name, 'profile').lower()}"
        profiles.append(
            Profile(
                id=profile_id, name=name, description=description, settings=settings, built_in=True
            )
        )
    return profiles


class MasteringProfiles:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.folder = root / PROFILES_DIR
        self._lock = threading.Lock()

    def _own(self) -> list[Profile]:
        profiles = []
        for file in self.folder.glob("*.json"):
            try:
                body = ProfileBody.model_validate_json(file.read_text(encoding="utf-8"))
            except (OSError, ValidationError):
                print(f"Skipping unreadable mastering profile {file}")
                continue
            profiles.append(Profile(id=file.stem, **body.model_dump()))
        return sorted(profiles, key=lambda profile: profile.name.lower())

    def list(self) -> list[Profile]:
        return [*_built_in(), *self._own()]

    def save(self, body: ProfileBody) -> Profile:
        """Replaces an own profile with the same name."""
        with self._lock:
            profiles = self.list()
            same = [p for p in profiles if p.name.lower() == body.name.lower()]
            if any(profile.built_in for profile in same):
                raise ProjectError(
                    f"“{body.name}” is an included profile. Please choose another name."
                )
            self.folder.mkdir(parents=True, exist_ok=True)
            file = (
                self.folder / f"{same[0].id}.json"
                if same
                else unused_path(self.folder / f"{slugify(body.name, 'profile')}.json")
            )
            write_json(file, body.model_dump())
            return Profile(id=file.stem, **body.model_dump())

    def remove(self, profile_id: str) -> None:
        file = self.folder / f"{profile_id}.json"
        if not re.fullmatch(r"[\w-]+", profile_id) or not file.is_file():
            raise ProjectError(f"Profile not found: {profile_id}")
        with self._lock:
            move_to_trash(file, self.root)
