"""The studio's global settings; shares config.json in the data folder with the command line."""

from __future__ import annotations

import json
import shutil
import time
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

from clipweaver.app_config import _default_config_path, default_projects_dir, load_app_config
from clipweaver.studio.budget import Budget
from clipweaver.studio.library import LIBRARY_DIR, EffectLibrary
from clipweaver.studio.listen import Listener
from clipweaver.studio.media import Media
from clipweaver.studio.profiles import MasteringProfiles
from clipweaver.studio.project_profiles import ProjectProfiles
from clipweaver.studio.projects import ProjectError, ProjectStore, is_network_path, write_json
from clipweaver.studio.providers import Providers

if TYPE_CHECKING:
    from pathlib import Path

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


class Studio:
    """Everything the routes share. Settings can change while the server runs."""

    def __init__(self, config_path: Path | None = None, projects_root: Path | None = None) -> None:
        self.config_path = config_path or _default_config_path()
        self.providers = Providers(self.config_path)
        self.listener = Listener()
        self._fixed_root = projects_root
        self.budget = Budget(self._calls_file, DEFAULT_LIMIT)
        self.reload()

    def reload(self) -> None:
        self.app_config = load_app_config(self.config_path if self.config_path.exists() else None)
        root = self._fixed_root or self.app_config.project_root_dir
        root = root or default_projects_dir()
        self.store = ProjectStore(root.resolve())
        self.library = EffectLibrary(self.store.root)
        self.profiles = MasteringProfiles(self.store.root)
        self.project_profiles = ProjectProfiles(self.store)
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
        }

    def update(self, body: SettingsBody) -> None:
        base = self.config_path.parent
        for name in ("ffmpeg", "ffprobe"):
            # "Copy as path" in Windows puts quotes around it.
            setattr(body, name, getattr(body, name).strip().strip('"'))
        for name in ("cover_images_dir", "ttf_fonts_dir"):
            value = getattr(body, name).strip()
            if value and not (base / value).is_dir():
                raise ProjectError(f"Folder not found: {value}")
        for name in ("ffmpeg", "ffprobe"):
            value = getattr(body, name)
            if is_network_path(value):
                raise ProjectError(f"Programs on network drives are not allowed: {value}")
            if value and not (base / value).is_file():
                raise ProjectError(f"Program not found: {value}")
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
