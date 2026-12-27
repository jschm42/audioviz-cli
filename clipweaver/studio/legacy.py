"""Imports command line configs (render JSON files) as studio projects."""

from __future__ import annotations

import ast
import json
import operator
import re
import shutil
from typing import TYPE_CHECKING, Any

from clipweaver.config import ConfigError, _resolve_path
from clipweaver.make_ass import AssgenError
from clipweaver.studio.lyrics import import_lyrics
from clipweaver.studio.mastering import default_mastering
from clipweaver.studio.projects import (
    Clip,
    Project,
    ProjectError,
    is_network_path,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from clipweaver.app_config import AppConfig
    from clipweaver.studio.projects import ProjectStore

# The command line renderer always draws at this size.
WIDTH, HEIGHT = 1280, 720
_CONFIG_KEYS = {"background_image", "audio", "spectrum", "overlay_text", "output"}
_COLOR_NAMES = {
    "white": "#ffffff",
    "black": "#000000",
    "red": "#ff0000",
    "green": "#008000",
    "lime": "#00ff00",
    "blue": "#0000ff",
    "yellow": "#ffff00",
    "cyan": "#00ffff",
    "magenta": "#ff00ff",
    "gray": "#808080",
    "grey": "#808080",
    "silver": "#c0c0c0",
    "orange": "#ffa500",
    "gold": "#ffd700",
    "pink": "#ffc0cb",
    "purple": "#800080",
}
_LYRICS_TYPES = {".txt", ".lrc", ".srt", ".ass", ".ssa", ".json"}
_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def find_configs(root: Path) -> list[str]:
    """Command line configs in the project folder and its direct subfolders."""
    found = []
    for file in [*sorted(root.glob("*.json")), *sorted(root.glob("*/*.json"))]:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and "version" not in data and _CONFIG_KEYS & data.keys():
            found.append(str(file))
    return found


def import_config(store: ProjectStore, config: Path, app: AppConfig) -> tuple[str, list[str]]:
    """Creates a project from a config. Returns its id and what could not be taken over."""
    try:
        data = json.loads(config.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ProjectError(f"{config} is not readable: {exc}") from exc
    if not isinstance(data, dict) or not _CONFIG_KEYS & data.keys():
        raise ProjectError(f"{config} is not a ClipWeaver config.")

    warnings: list[str] = []
    title = config.parent.name if config.stem in ("project", "config") else config.stem
    try:
        project = Project(title=title or "Import", mastering=_mastering(data))
        _apply_text(project, data.get("overlay_text") or {})
        _apply_spectrum(project, data.get("spectrum") or {})
        _apply_output(project, data.get("output") or {})
    except (ConfigError, ValueError, TypeError, AttributeError) as exc:
        raise ProjectError(f"{config} contains invalid values: {exc}") from exc

    project_id = store.create(project)

    def copy(kind: str, value: str | None, search: Path | None) -> str | None:
        if value and is_network_path(value):
            warnings.append(f"Network path not imported: {value}")
            return None
        source = _resolve_path(config.parent, value or None, (search,))
        if source is None:
            return None
        if not source.is_file():
            warnings.append(f"File is missing: {source}")
            return None
        try:
            target = store.new_asset(project_id, kind, source.name)
        except ProjectError as exc:
            warnings.append(str(exc))
            return None
        shutil.copy2(source, target)
        return f"assets/{target.name}"

    image = copy("background", data.get("background_image"), app.cover_images_dir)
    project.background.clips = [Clip(src=image)] if image else []
    project.audio = copy("audio", data.get("audio"), None)
    font = (data.get("overlay_text") or {}).get("font")
    project.text.items[0].style.font = copy("font", font, app.ttf_fonts_dir)
    project.lyrics.text = _lyrics(config, data.get("lyrics"), warnings)
    if not data.get("audio"):
        warnings.append("The config names no song. Please choose one in the project.")
    store.save(project_id, project)
    return project_id, warnings


def _lyrics(config: Path, value: str | None, warnings: list[str]) -> str:
    if value and is_network_path(value):
        warnings.append(f"Network path not imported: {value}")
        return ""
    source = _resolve_path(config.parent, value or None)
    if source is None:
        return ""
    if source.suffix.lower() not in _LYRICS_TYPES:
        warnings.append(f"Lyrics not imported, unknown file type: {source.name}")
        return ""
    try:
        return import_lyrics(source.name, source.read_text(encoding="utf-8"))
    except (OSError, ValueError, AssgenError) as exc:
        warnings.append(f"Lyrics not imported: {exc}")
        return ""


def _mastering(data: dict[str, Any]) -> dict[str, Any]:
    merged = default_mastering()
    old = data.get("mastering")
    if not old:
        return merged
    merged["enabled"] = merged["eq"]["enabled"] = True
    for key, value in old.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] |= value
        else:
            merged[key] = value
    if "eq" not in old:
        merged["eq"]["enabled"] = False
    limiter = merged["limiter"]
    if "hold" in limiter and "release" not in old.get("limiter", {}):
        limiter["release"] = limiter["hold"]
    # The sliders need plain numbers instead of texts such as "-18dB".
    for block in ("compressor", "expander", "limiter"):
        for key, value in merged[block].items():
            if isinstance(value, str) and (
                match := re.fullmatch(r"\s*(-?[\d.]+)\s*(?:dB)?\s*", value, re.I)
            ):
                merged[block][key] = float(match[1])
    return merged


def _apply_text(project: Project, data: dict[str, Any]) -> None:
    text = (data.get("text") or "").strip()
    project.text.enabled = bool(text)
    if not text:
        return
    item = project.text.items[0]
    item.content = text.replace("{filename}", "{title}")
    size = int(data.get("fontsize", 48))
    effects = data.get("effects") or {}
    x, y = _center(
        data.get("position", "(w-text_w)/2:(h-text_h)-40"), 0.5 * size * len(text), 1.2 * size
    )
    color, _ = _color(data.get("color"), "#ffffff")
    shadow, shadow_opacity = _color(effects.get("shadow_color"), "#000000")
    border, _ = _color(effects.get("border_color"), "#000000")
    box, box_opacity = _color(effects.get("box_color"), "#000000")

    def percent(value: Any) -> float:
        return 100 * float(value or 0) / size

    changes = {
        "size": 100 * size / HEIGHT,
        "color": color,
        "bold": False,
        "x": x,
        "y": y,
        "shadow_color": shadow,
        "shadow_opacity": shadow_opacity if effects.get("shadow_color") else 0,
        "shadow_blur": 0,
        "shadow_x": percent(effects.get("shadow_x")),
        "shadow_y": percent(effects.get("shadow_y")),
        "border_color": border,
        "border_width": percent(effects.get("border_width")),
        "box": bool(effects.get("box", "box_color" in effects or "box_border" in effects)),
        "box_color": box,
        "box_opacity": box_opacity,
        "box_padding": percent(effects.get("box_border")),
    }
    item.style = type(item.style).model_validate(item.style.model_dump() | changes)


def _apply_spectrum(project: Project, data: dict[str, Any]) -> None:
    waves = data.get("mode", "spectrum") == "waves"
    width, height = (int(part) for part in str(data.get("size", "1280x200")).split("x"))
    if waves:
        width = int(data.get("waves_width") or width)
        height = int(data.get("waves_height") or height)
        x, y = 0.5, 1 - height / 2 / HEIGHT
    else:
        x, y = _center(data.get("position", "0:520"), width, height)
    color, _ = _color(data.get("waves_color") if waves else None, "#ffffff")
    look = project.visualizer
    project.visualizer = type(look).model_validate(
        look.model_dump()
        | {
            "enabled": bool(data.get("enabled", True)),
            "style": "line" if waves else "bars",
            "color": color,
            "color_end": color,
            "x": x,
            "y": y,
            "width": min(1, max(0.05, width / WIDTH)),
            "height": min(1, max(0.02, height / HEIGHT)),
            "thickness": min(1, 0.15 * int(data.get("waves_thickness", 1))) if waves else 0.6,
        }
    )


def _apply_output(project: Project, data: dict[str, Any]) -> None:
    if data.get("fps") in (24, 25, 30, 50, 60):
        project.canvas.fps = data["fps"]
    match = re.fullmatch(r"\s*([\d.]+)\s*([kKmM]?)\s*", str(data.get("bitrate", "")))
    if match:
        mbit = float(match[1]) / {"k": 1000, "m": 1, "": 1e6}[match[2].lower()]
        project.export.video_mbit = min(100, max(0.5, mbit))


def _color(value: Any, default: str) -> tuple[str, float]:
    """FFmpeg colours such as white, #8A2A2A, 0x8A2A2A or black@0.4."""
    name, _, alpha = str(value or default).partition("@")
    name = name.strip().lower().replace("0x", "#")
    opacity = float(alpha) if re.fullmatch(r"[\d.]+", alpha) else 1.0
    if re.fullmatch(r"#[0-9a-f]{6}", name):
        return name, min(1, opacity)
    return _COLOR_NAMES.get(name, default), min(1, opacity)


def _center(position: str, width: float, height: float) -> tuple[float, float]:
    """Centre (0..1) of something placed with an FFmpeg position like (w-text_w)/2:20."""
    names = {"w": WIDTH, "h": HEIGHT, "text_w": width, "text_h": height, "tw": width, "th": height}
    names |= {"main_w": WIDTH, "main_h": HEIGHT, "overlay_w": width, "overlay_h": height}
    # In the overlay filter, W and H are the picture and w and h the inserted element.
    if re.search(r"\b[WH]\b", position):
        names |= {"W": WIDTH, "H": HEIGHT, "w": width, "h": height}
    x_text, _, y_text = position.partition(":")
    x = _evaluate(x_text, names, lambda: (WIDTH - width) / 2)
    y = _evaluate(y_text, names, lambda: HEIGHT - height - 40)
    return (
        min(1, max(0, (x + width / 2) / WIDTH)),
        min(1, max(0, (y + height / 2) / HEIGHT)),
    )


def _evaluate(text: str, names: dict[str, float], default: Callable[[], float]) -> float:
    def visit(node: ast.AST) -> float:
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            return _OPERATORS[type(node.op)](visit(node.left), visit(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -visit(node.operand)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name):
            return names[node.id]
        raise ValueError(text)

    try:
        return visit(ast.parse(text.strip(), mode="eval").body)
    except (SyntaxError, ValueError, KeyError, ZeroDivisionError):
        return default()
