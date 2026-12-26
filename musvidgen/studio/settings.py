"""The studio's global settings; shares ~/.musvidgen/config.json with the command line."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

import anthropic
from pydantic import BaseModel, ConfigDict, Field

from musvidgen.app_config import _default_config_path, load_app_config
from musvidgen.studio.ai import MODEL
from musvidgen.studio.budget import Budget
from musvidgen.studio.library import LIBRARY_DIR, EffectLibrary
from musvidgen.studio.media import Media
from musvidgen.studio.projects import ProjectError, ProjectStore, is_network_path, write_json

LIMIT_KEY = "studio_ai_limit_usd"
DEFAULT_LIMIT = 10.0


class SettingsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ffmpeg: str = ""
    ffprobe: str = ""
    cover_images_dir: str = ""
    ttf_fonts_dir: str = ""
    project_root_dir: str = ""
    studio_ai_limit_usd: float = Field(DEFAULT_LIMIT, ge=0, le=10_000)


class AccessError(RuntimeError):
    """Raised when Claude cannot be reached with the stored credentials."""


class Studio:
    """Everything the routes share. Settings can change while the server runs."""

    def __init__(self, config_path: Path | None = None, projects_root: Path | None = None) -> None:
        self.config_path = config_path or _default_config_path()
        self.key_path = self.config_path.with_name("anthropic.key")
        self._fixed_root = projects_root
        self.budget = Budget(self._calls_file, DEFAULT_LIMIT)
        self.reload()

    def reload(self) -> None:
        self.app_config = load_app_config(self.config_path if self.config_path.exists() else None)
        root = self._fixed_root or self.app_config.project_root_dir
        self.store = ProjectStore((root or Path.home() / "musvidgen-projects").resolve())
        self.library = EffectLibrary(self.store.root)
        self.media = Media(self.app_config.ffmpeg)
        self.budget.max_cost = float(self._read().get(LIMIT_KEY, DEFAULT_LIMIT))

    def _calls_file(self) -> Path:
        # One file per month, because the limit applies per month.
        return self.store.root / LIBRARY_DIR / f"calls-{time.strftime('%Y-%m')}.jsonl"

    def _read(self) -> dict[str, Any]:
        if not self.config_path.exists():
            return {}
        return json.loads(self.config_path.read_text(encoding="utf-8"))

    def settings(self) -> dict[str, Any]:
        data = self._read()
        values = {name: data.get(name) or "" for name in SettingsBody.model_fields}
        values[LIMIT_KEY] = self.budget.max_cost
        return {
            "values": values,
            "configPath": str(self.config_path),
            "projectsRoot": str(self.store.root),
            "rootIsFixed": self._fixed_root is not None,
            "ffmpegFound": shutil.which(self.app_config.ffmpeg) is not None,
            "keyStored": self.key_path.exists(),
            "keyFromEnvironment": bool(os.environ.get("ANTHROPIC_API_KEY")),
        }

    def update(self, body: SettingsBody) -> None:
        base = self.config_path.parent
        for name in ("cover_images_dir", "ttf_fonts_dir"):
            value = getattr(body, name).strip()
            if value and not (base / value).is_dir():
                raise ProjectError(f"Ordner nicht gefunden: {value}")
        for name in ("ffmpeg", "ffprobe"):
            value = getattr(body, name).strip()
            if is_network_path(value):
                raise ProjectError(f"Programme von Netzlaufwerken sind nicht erlaubt: {value}")
            if value and not (base / value).is_file():
                raise ProjectError(f"Programm nicht gefunden: {value}")
        data = self._read()
        for name, value in body.model_dump().items():
            value = value.strip() if isinstance(value, str) else value
            if value == "":
                data.pop(name, None)
            else:
                data[name] = value
        base.mkdir(parents=True, exist_ok=True)
        write_json(self.config_path, data)
        self.reload()

    def store_key(self, key: str) -> None:
        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        self.key_path.touch(mode=0o600)
        self.key_path.write_text(key.strip(), encoding="utf-8")

    def forget_key(self) -> None:
        with contextlib.suppress(FileNotFoundError):
            self.key_path.unlink()

    def claude(self) -> anthropic.Anthropic:
        """Uses the key from the settings page, else the environment or `ant auth login`."""
        if self.key_path.exists():
            return anthropic.Anthropic(api_key=self.key_path.read_text(encoding="utf-8").strip())
        return anthropic.Anthropic()

    def check_claude(self) -> None:
        """Free request that shows whether the credentials work."""
        try:
            self.claude().models.retrieve(MODEL)
        except TypeError as exc:  # raised by the SDK when it finds no credentials
            raise AccessError("Es ist kein Zugang zur Claude API eingerichtet.") from exc
        except anthropic.AuthenticationError as exc:
            raise AccessError("Der Schlüssel für die Claude API ist ungültig.") from exc
        except anthropic.APIError as exc:
            raise AccessError(f"Die Claude API antwortet nicht: {exc.message}") from exc
