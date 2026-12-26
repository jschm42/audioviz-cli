"""Effects that are available in every project."""

from __future__ import annotations

import re
import threading
import time
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, ValidationError

from clipweaver.studio.projects import (
    Effect,
    ProjectError,
    move_to_trash,
    slugify,
    unused_path,
    write_json,
)

if TYPE_CHECKING:
    from pathlib import Path

LIBRARY_DIR = ".effects"


class LibraryEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effect: Effect
    prompt: str = ""
    comment: str = ""
    cost: float = 0
    created: float = 0
    thumbnail: str = ""  # base64 JPEG


class EffectLibrary:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.folder = root / LIBRARY_DIR
        self._lock = threading.Lock()

    def list(self) -> list[LibraryEntry]:
        entries = []
        for file in self.folder.glob("*.json"):
            try:
                entries.append(LibraryEntry.model_validate_json(file.read_text(encoding="utf-8")))
            except (OSError, ValidationError):
                print(f"Skipping unreadable effect {file}")
        return sorted(entries, key=lambda entry: entry.created, reverse=True)

    def add(self, entry: LibraryEntry) -> LibraryEntry:
        with self._lock:
            self.folder.mkdir(parents=True, exist_ok=True)
            file = unused_path(self.folder / f"{slugify(entry.effect.name, 'effekt')}.json")
            entry.effect.id = file.stem
            entry.created = time.time()
            write_json(file, entry.model_dump())
            return entry

    def add_file(self, data: Any) -> LibraryEntry:
        """Accepts an exported library entry or a bare effect, as the shader test writes it."""
        try:
            if isinstance(data, dict) and "effect" not in data:
                data = {"effect": data}
            return self.add(LibraryEntry.model_validate(data))
        except ValidationError as exc:
            first = exc.errors()[0]
            place = ".".join(str(part) for part in first["loc"])
            raise ProjectError(f"Das ist keine Effektdatei ({place}: {first['msg']})") from exc

    def remove(self, effect_id: str) -> None:
        file = self.folder / f"{effect_id}.json"
        if not re.fullmatch(r"[\w-]+", effect_id) or not file.is_file():
            raise ProjectError(f"Effekt nicht gefunden: {effect_id}")
        with self._lock:
            move_to_trash(file, self.root)
