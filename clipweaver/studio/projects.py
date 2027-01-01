"""Studio projects: one folder per project, everything the video needs inside it."""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
import unicodedata
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from clipweaver.config import MasteringConfig, _parse_mastering_config
from clipweaver.studio.mastering import check_mastering, default_mastering

# Not project.json: older command line projects already use that name.
PROJECT_FILE = "studio.json"
TRASH_DIR = ".trash"
# YouTube treats longer portrait videos as normal ones.
MAX_SHORT_SECONDS = 180
YOUTUBE_TITLE_LENGTH = 100
YOUTUBE_DESCRIPTION_LENGTH = 5000
FILE_TYPES = {
    "audio": {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".aac"},
    "background": {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".m4v", ".mov", ".webm", ".mkv"},
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "font": {".ttf", ".otf", ".woff2"},
}

Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
Asset = Annotated[str, StringConstraints(pattern=r"^assets/[^/\\]+$")]
# A file of the project or one of the fonts in frontend/src/fonts.ts.
Font = Annotated[str, StringConstraints(pattern=r"^(assets/[^/\\]+|builtin/[a-z0-9-]+)$")]
Share = Annotated[float, Field(ge=0, le=1)]
AudioSource = Literal["level", "bass", "mid", "treble", "onset", "beat"]


class ProjectError(ValueError):
    """Raised when a project cannot be read, written or found."""


class _Model(BaseModel):
    # Unknown fields are errors, so that frontend and server cannot drift apart unnoticed.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Modulation(_Model):
    source: AudioSource
    amount: float


class EffectParam(_Model):
    label: str
    min: float
    max: float
    value: float
    mod: Modulation | None = None


class Effect(_Model):
    """Same shape as Effect in frontend/src/effects/index.ts."""

    id: str
    name: str
    type: Literal["fullscreen"] = "fullscreen"
    blend: Literal["normal", "screen"]
    historySeconds: float = Field(ge=0, le=15)  # noqa: N815
    palette: list[Color] = Field(min_length=5, max_length=5)
    params: dict[Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$")], EffectParam]
    shader: str = Field(max_length=100_000)


class TextStyle(_Model):
    """Sizes are percent of the shorter video side, positions 0..1 from the top left."""

    font: Font | None = None
    bold: bool = True
    size: float = Field(5.5, ge=0.5, le=40)
    color: Color = "#ffffff"
    align: Literal["left", "center", "right"] = "center"
    x: Share = 0.5
    y: Share = 0.9
    # Shadow, border and padding are percent of the font size.
    shadow_color: Color = "#000000"
    shadow_opacity: Share = 0.7
    shadow_blur: float = Field(35, ge=0, le=200)
    shadow_x: float = Field(0, ge=-100, le=100)
    shadow_y: float = Field(0, ge=-100, le=100)
    border_color: Color = "#000000"
    border_width: float = Field(0, ge=0, le=30)
    box: bool = False
    box_color: Color = "#000000"
    box_opacity: Share = 0.4
    box_padding: float = Field(30, ge=0, le=200)
    # Applies to the finished text, together with its shadow, glow, border and box.
    opacity: Share = 1
    # A gradient runs from `color` to `color_end`.
    gradient: Literal["none", "vertical", "horizontal"] = "none"
    color_end: Color = "#ffb347"
    glow_color: Color = "#ffffff"
    glow_opacity: Share = 0
    glow_size: float = Field(40, ge=0, le=200)  # percent of the font size
    # How the text appears, and how many seconds that takes.
    animation: Literal["none", "rise", "zoom", "words", "letters"] = "none"
    animation_seconds: float = Field(0.8, ge=0.1, le=10)


class Clip(_Model):
    """A picture or a video behind the effect. The sound of videos is not used."""

    src: Asset
    # Seconds on screen, fades included. None shows a video in full length.
    duration: float | None = Field(None, ge=0.2, le=3600)


class Background(_Model):
    # Shown one after the other and repeated until the song ends.
    clips: list[Clip] = Field(default_factory=list, max_length=200)
    transition: float = Field(1, ge=0, le=10)  # seconds of cross-fade
    fit: Literal["cover", "contain"] = "cover"
    brightness: Share = 0.75
    color: Color = "#000000"

    @model_validator(mode="before")
    @classmethod
    def _from_single_image(cls, data: Any) -> Any:
        # Projects written before there were several clips.
        if isinstance(data, dict) and "image" in data:
            data = dict(data)
            image = data.pop("image")
            data.setdefault("clips", [{"src": image}] if image else [])
        return data


class Visualizer(_Model):
    enabled: bool = False
    style: Literal["bars", "mirror", "dots", "line", "area", "curve", "hills"] = "bars"
    shape: Literal["flat", "ring"] = "flat"
    color: Color = "#ffffff"
    color_mid: Color | None = None  # None mixes the other two
    color_end: Color = "#ffffff"
    gradient: Literal["across", "up", "loudness"] = "across"
    opacity: Share = 0.9
    x: Share = 0.5
    y: Share = 0.78
    width: float = Field(0.8, ge=0.05, le=1)
    height: float = Field(0.2, ge=0.02, le=1)
    thickness: float = Field(0.6, ge=0.05, le=1)
    gain: float = Field(1, ge=0.1, le=5)
    radius: float = Field(0.2, ge=0.02, le=0.6)  # of a ring, in shares of the shorter video side
    rotation: float = Field(0, ge=-180, le=180)  # degrees, clockwise
    spin: float = Field(0, ge=-90, le=90)  # degrees per second, only for a ring
    pulse: Share = 0  # how much it grows with the bass
    glow: Share = 0
    # The fields below only change styles that show frequencies.
    bars: int = Field(64, ge=4, le=128)
    roundness: Share = 0
    segments: int = Field(0, ge=0, le=40)  # blocks per bar, 0 is off
    fall: float = Field(0, ge=0, le=2)  # seconds from the top to the bottom
    peak_hold: float = Field(0, ge=0, le=2)  # seconds, 0 shows no peak markers
    # Hz, within what analysis.py measures. The limits keep low below high.
    low: float = Field(40, ge=40, le=1000)
    high: float = Field(16000, ge=1500, le=16000)
    order: Literal["rising", "falling", "center", "edges"] = "rising"
    contrast: float = Field(1, ge=0.3, le=4)


class TextItem(_Model):
    content: str = Field("{title}", max_length=2000)
    seconds: float = Field(8, ge=0.2, le=3600)  # on screen in a sequence, fades included
    style: TextStyle = Field(default_factory=TextStyle)


class _Layer(_Model):
    enabled: bool = True
    mode: Literal["together", "sequence"] = "together"
    repeat: bool = True  # a sequence starts over until the song ends
    fade: float = Field(0, ge=0, le=5)  # seconds to fade in and out, 0 is off


class ImageItem(_Model):
    src: Asset
    seconds: float = Field(8, ge=0.2, le=3600)  # on screen in a sequence, fades included
    # The longer side of the image in percent of the shorter video side.
    size: float = Field(30, ge=1, le=200)
    x: Share = 0.5
    y: Share = 0.5
    opacity: Share = 1
    rotation: float = Field(0, ge=-180, le=180)  # degrees, clockwise
    # Corner radius and shadow are percent of the shorter image side.
    corners: float = Field(0, ge=0, le=50)
    shadow_color: Color = "#000000"
    shadow_opacity: Share = 0
    shadow_blur: float = Field(15, ge=0, le=200)
    shadow_x: float = Field(5, ge=-100, le=100)
    shadow_y: float = Field(5, ge=-100, le=100)


class ImageLayer(_Layer):
    """Pictures in front of the effect, such as a logo or a cover."""

    items: list[ImageItem] = Field(default_factory=list, max_length=50)


class TextLayer(_Layer):
    items: list[TextItem] = Field(default_factory=lambda: [TextItem()], max_length=50)

    @model_validator(mode="before")
    @classmethod
    def _from_single_text(cls, data: Any) -> Any:
        # Projects written before there were several texts.
        if isinstance(data, dict) and "items" not in data and data.keys() & {"content", "style"}:
            data = dict(data)
            data["items"] = [{key: data.pop(key) for key in ("content", "style") if key in data}]
        return data


class Lyrics(_Model):
    enabled: bool = True
    text: str = Field("", max_length=100_000)
    offset: float = Field(0, ge=-60, le=60)
    fade: float = Field(0.25, ge=0, le=3)
    style: TextStyle = Field(default_factory=lambda: TextStyle(y=0.5, size=6))


class Canvas(_Model):
    # H.264 needs even sizes.
    width: int = Field(1920, ge=128, le=3840, multiple_of=2)
    height: int = Field(1080, ge=128, le=3840, multiple_of=2)
    fps: Literal[24, 25, 30, 50, 60] = 30


class Short(_Model):
    """A part of the song that becomes a portrait video of its own, in seconds."""

    start: float = Field(0, ge=0, le=36_000)
    seconds: float = Field(30, ge=1, le=MAX_SHORT_SECONDS)


class Export(_Model):
    filename: str = Field("", max_length=120)
    video_mbit: float = Field(10, ge=0.5, le=100)
    audio_kbps: int = Field(256, ge=64, le=512)
    srt: bool = False  # saves the lyrics as subtitles next to every video
    shorts: list[Short] = Field(default_factory=list, max_length=20)


class Rights(_Model):
    """Saved inside every exported video, see metadata.py."""

    copyright: str = Field("", max_length=300)
    license: str = Field("", max_length=300)
    ai: Literal["none", "edited", "created"] = "none"


class YouTube(_Model):
    title: str = Field("", max_length=YOUTUBE_TITLE_LENGTH)
    # Without what the browser adds: links, lyrics, copyright and hashtags.
    description: str = Field("", max_length=YOUTUBE_DESCRIPTION_LENGTH)
    tags: str = Field("", max_length=1000)  # separated by commas
    hashtags: str = Field("", max_length=500)
    lyrics: bool = False
    rights: bool = True


class Publishing(_Model):
    """Texts to copy when uploading the video, see publishing.py."""

    artist: str = Field("", max_length=200)
    style: str = Field("", max_length=2000)  # of the music, for the model
    about: str = Field("", max_length=4000)  # notes for the model
    from_lyrics: bool = False  # sends the lyrics to the model
    language: str = Field("English", max_length=40)
    links: str = Field("", max_length=2000)
    youtube: YouTube = Field(default_factory=YouTube)


class Project(_Model):
    version: Literal[2] = 2
    title: str = Field(min_length=1, max_length=200)
    audio: Asset | None = None
    background: Background = Field(default_factory=Background)
    effect: Effect | None = None
    effect_opacity: Share = 1
    visualizer: Visualizer = Field(default_factory=Visualizer)
    images: ImageLayer = Field(default_factory=ImageLayer)
    text: TextLayer = Field(default_factory=TextLayer)
    lyrics: Lyrics = Field(default_factory=Lyrics)
    canvas: Canvas = Field(default_factory=Canvas)
    export: Export = Field(default_factory=Export)
    rights: Rights = Field(default_factory=Rights)
    publishing: Publishing = Field(default_factory=Publishing)
    # Same format as "mastering" in the command line configs.
    mastering: dict[str, Any] = Field(default_factory=default_mastering)

    @field_validator("mastering")
    @classmethod
    def _mastering_is_valid(cls, value: dict[str, Any]) -> dict[str, Any]:
        check_mastering(value)
        return value

    def mastering_config(self) -> MasteringConfig:
        return _parse_mastering_config(self.mastering)


def is_network_path(value: str) -> bool:
    """Opening such a path makes Windows sign in to a computer that somebody else may have named."""
    return value.strip().replace("\\", "/").startswith("//")


def slugify(text: str, fallback: str) -> str:
    text = text.replace("ß", "ss")
    for umlaut, plain in (("ä", "ae"), ("ö", "oe"), ("ü", "ue")):
        text = text.replace(umlaut, plain).replace(umlaut.upper(), plain.capitalize())
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", ascii_text).strip("-")
    return slug[:60] or fallback


def unused_path(path: Path) -> Path:
    candidate, number = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}-{number}{path.suffix}")
        number += 1
    return candidate


def write_json(path: Path, data: Any) -> None:
    """Replaces the file in one step, so a crash never leaves half a file."""
    partial = path.with_name(f".{path.name}.partial")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    partial.replace(path)


class ProjectStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = threading.RLock()

    def folder(self, project_id: str) -> Path:
        folder = self.root / project_id
        if not re.fullmatch(r"[\w-]+", project_id) or not (folder / PROJECT_FILE).is_file():
            raise ProjectError(f"Project not found: {project_id}")
        return folder

    def list(self) -> list[dict[str, Any]]:
        entries = []
        for file in self.root.glob(f"*/{PROJECT_FILE}"):
            if not re.fullmatch(r"[\w-]+", file.parent.name):
                continue
            entry: dict[str, Any] = {
                "id": file.parent.name,
                "title": file.parent.name,
                "updated": file.stat().st_mtime,
                "thumbnail": (file.parent / "cache" / "thumbnail.jpg").is_file(),
                "error": None,
            }
            try:
                entry["title"] = self.load(file.parent.name).title
            except ProjectError as exc:
                entry["error"] = str(exc)
            entries.append(entry)
        return sorted(entries, key=lambda entry: entry["updated"], reverse=True)

    def load(self, project_id: str) -> Project:
        file = self.folder(project_id) / PROJECT_FILE
        try:
            # Windows cannot replace a file while it is being read.
            with self._lock:
                content = file.read_text(encoding="utf-8")
            return Project.model_validate_json(content)
        except (OSError, ValueError) as exc:
            raise ProjectError(f"{file} is damaged: {exc}") from exc

    def save(self, project_id: str, project: Project) -> None:
        with self._lock:
            write_json(self.folder(project_id) / PROJECT_FILE, project.model_dump())

    def create(self, project: Project) -> str:
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            folder = unused_path(self.root / slugify(project.title, "project"))
            for name in ("assets", "cache", "exports"):
                (folder / name).mkdir(parents=True)
            write_json(folder / PROJECT_FILE, project.model_dump())
            return folder.name

    def duplicate(self, project_id: str) -> str:
        with self._lock:
            source = self.folder(project_id)
            project = self.load(project_id)
            project.title = f"{project.title[:190]} copy"
            copy_id = self.create(project)
            shutil.copytree(source / "assets", self.root / copy_id / "assets", dirs_exist_ok=True)
            thumbnail = source / "cache" / "thumbnail.jpg"
            if thumbnail.is_file():
                shutil.copy2(thumbnail, self.root / copy_id / "cache")
            return copy_id

    def trash(self, project_id: str) -> Path:
        """Moves the project aside instead of deleting the user's music and pictures."""
        with self._lock:
            return move_to_trash(self.folder(project_id), self.root)

    def new_asset(self, project_id: str, kind: str, name: str) -> Path:
        """An unused path for a new file of the project."""
        suffix = Path(name).suffix.lower()
        if suffix not in FILE_TYPES.get(kind, ()):
            allowed = ", ".join(sorted(FILE_TYPES.get(kind, ())))
            raise ProjectError(f"{name}: this file type is not possible. Allowed are {allowed}")
        assets = self.folder(project_id) / "assets"
        assets.mkdir(exist_ok=True)
        return unused_path(assets / f"{slugify(Path(name).stem, kind)}{suffix}")

    def file(self, project_id: str, relative: str) -> Path:
        """A file the browser may read: media, exports and generated files only."""
        folder = self.folder(project_id).resolve()
        path = (folder / relative).resolve()
        allowed = any(path.is_relative_to(folder / n) for n in ("assets", "cache", "exports"))
        if not allowed or not path.is_file():
            raise ProjectError(f"File not found: {relative}")
        return path


def move_to_trash(path: Path, root: Path) -> Path:
    trash = root / TRASH_DIR
    trash.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = unused_path(trash / f"{path.stem}-{stamp}{path.suffix}")
    try:
        path.rename(target)
    except OSError as exc:
        raise ProjectError(f"{path.name} is in use: {exc.strerror}") from exc
    return target
