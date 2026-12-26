from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterable


class ConfigError(ValueError):
    """Raised when configuration validation fails."""


@dataclass
class SpectrumConfig:
    enabled: bool = True
    mode: str = "spectrum"
    size: str = "1280x200"
    color: str = "intensity"
    slide: str = "scroll"
    waves_mode: str = "line"
    waves_rate: int = 30
    waves_samples: int | None = None
    waves_color: str | None = None
    waves_transparent: bool = True
    waves_width: int | None = None
    waves_height: int | None = None
    waves_thickness: int = 1
    waves_centered: bool = False
    waves_draw: str | None = None
    waves_scale: str | None = None
    waves_legacy: bool = False
    position: str = "0:520"


@dataclass
class OverlayTextEffects:
    shadow_color: str | None = None
    shadow_x: int | None = None
    shadow_y: int | None = None
    border_color: str | None = None
    border_width: int | None = None
    box: bool | None = None
    box_color: str | None = None
    box_border: int | None = None


@dataclass
class OverlayTextConfig:
    text: str
    font: Path | None = None
    fontsize: int = 48
    color: str = "white"
    position: str = "(w-text_w)/2:(h-text_h)-40"
    effects: OverlayTextEffects | None = None


@dataclass
class OutputConfig:
    path: Path
    codec: str = "libx264"
    fps: int = 30
    bitrate: str = "4000k"
    audio_codec: str = "aac"


def _default_eq_curve() -> list[tuple[float, float]]:
    return [
        (30.0, -24.0),
        (40.0, -6.0),
        (80.0, -2.0),
        (120.0, -1.0),
        (180.0, 0.0),
        (200.0, 0.0),
    ]


@dataclass
class MasteringConfig:
    enabled: bool = True
    sample_rate: int = 44100
    highpass: float = 20.0
    highpass_poles: int = 2
    lowpass: float | None = None
    compressor_threshold_db: float = -18.0
    compressor_noise_floor_db: float = -60.0
    compressor_ratio: float = 2.0
    compressor_attack_ms: float = 10.0
    compressor_release_ms: float = 120.0
    compressor_mode: str = "compand"
    expander_enabled: bool = False
    expander_threshold_db: float = -32.0
    expander_noise_floor_db: float = -70.0
    expander_ratio: float = 1.25
    expander_attack_ms: float = 5.0
    expander_release_ms: float = 120.0
    eq_enabled: bool = False
    eq_curve: list[tuple[float, float]] = field(default_factory=_default_eq_curve)
    eq_filter: str = "firequalizer"
    limiter_limit_db: float = -1.0
    limiter_attack_ms: float = 5.0
    limiter_release_ms: float = 10.0
    limiter_auto_level: bool = False
    loudnorm_integrated: float = -14.0
    loudnorm_true_peak: float = -1.0
    loudnorm_lra: float = 11.0
    codec: str = "libmp3lame"
    bitrate: str = "320k"
    wav_codec: str | None = None
    wav_bit_depth: int = 24
    validate: bool = False


@dataclass
class ProjectConfig:
    background_image: Path
    audio: Path | None
    lyrics: Path | None = None
    overlay_text: OverlayTextConfig | None = None
    spectrum: SpectrumConfig = field(default_factory=SpectrumConfig)
    output: OutputConfig | None = None
    mastering: MasteringConfig | None = None


def _resolve_path(
    config_dir: Path,
    value: str | None,
    search_dirs: Iterable[Path | None] | None = None,
) -> Path | None:
    if value is None:
        return None
    path = Path(value)
    if path.is_absolute():
        return path
    bases = [config_dir]
    if search_dirs:
        for directory in search_dirs:
            if directory:
                bases.append(directory)
    for base in bases:
        candidate = base / path
        if candidate.exists():
            return candidate
    return bases[0] / path


def _require_field(data: dict[str, Any], field: str) -> Any:
    if field not in data:
        raise ConfigError(f"Missing required field: {field}")
    return data[field]


def _parse_float(value: Any, default: float) -> float:
    if value is None:
        return default
    return float(value)


def _parse_int(value: Any, default: int) -> int:
    if value is None:
        return default
    return int(value)


def _parse_optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _parse_db(value: Any, default: float) -> float:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text.lower().endswith("db"):
        text = text[:-2].strip()
    return float(text)


def _parse_db_or_linear(value: Any, default_db: float) -> float:
    if value is None:
        return default_db
    if isinstance(value, str):
        text = value.strip()
        if text.lower().endswith("db"):
            return float(text[:-2].strip())
        value = float(text)
    val = float(value)
    if 0 < val <= 1:
        return 20.0 * math.log10(val)
    return val


def _parse_eq_curve(value: Any) -> list[tuple[float, float]] | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise ConfigError("mastering.eq.curve must be a list")
    curve: list[tuple[float, float]] = []
    for entry in value:
        if isinstance(entry, dict):
            freq = entry.get("freq")
            gain = entry.get("gain")
        elif isinstance(entry, (list, tuple)) and len(entry) == 2:
            freq, gain = entry
        else:
            raise ConfigError("mastering.eq.curve entries must be objects or [freq, gain]")
        if freq is None or gain is None:
            raise ConfigError("mastering.eq.curve entries must include freq and gain")
        curve.append((float(freq), float(gain)))
    return curve


def _mastering_section(mastering_data: dict[str, Any], name: str) -> dict[str, Any]:
    section = mastering_data.get(name) or {}
    if not isinstance(section, dict):
        raise ConfigError(f"mastering.{name} must be an object")
    return section


def _parse_compressor_mode(
    compressor_data: dict[str, Any],
    mastering_data: dict[str, Any],
) -> str:
    mode = (
        compressor_data.get("mode")
        or compressor_data.get("type")
        or mastering_data.get("compressor_mode")
        or "compand"
    )
    mode = str(mode).lower()
    if mode not in ("compand", "acompressor"):
        raise ConfigError("mastering.compressor.mode must be compand or acompressor")
    return mode


def _parse_eq(eq_data: dict[str, Any]) -> tuple[bool, list[tuple[float, float]], str]:
    """Return whether the EQ is on, its curve and its filter."""
    if not eq_data:
        return False, _default_eq_curve(), "firequalizer"
    curve = _parse_eq_curve(eq_data.get("curve"))
    eq_filter = str(eq_data.get("filter", "firequalizer")).lower()
    if eq_filter != "firequalizer":
        raise ConfigError("mastering.eq.filter must be firequalizer")
    return (
        bool(eq_data.get("enabled", True)),
        curve if curve is not None else _default_eq_curve(),
        eq_filter,
    )


def _parse_limiter_release(limiter_data: dict[str, Any]) -> float:
    release = _parse_optional_float(limiter_data.get("release"))
    hold = _parse_optional_float(limiter_data.get("hold"))
    if release is not None:
        return release
    return hold if hold is not None else 10.0


def _parse_dynamics(
    section: dict[str, Any],
    name: str,
    threshold_db: float,
    noise_floor_db: float,
    ratio: float,
) -> tuple[float, float, float]:
    """Return threshold, noise floor and ratio; the numbers passed in are the defaults."""
    threshold_db = _parse_db_or_linear(section.get("threshold"), threshold_db)
    noise_floor_db = _parse_db(section.get("noise_floor"), noise_floor_db)
    ratio = _parse_float(section.get("ratio"), ratio)
    if ratio < 1:
        raise ConfigError(f"mastering.{name}.ratio must be >= 1")
    if noise_floor_db > threshold_db:
        raise ConfigError(f"mastering.{name}.noise_floor must be <= threshold")
    return threshold_db, noise_floor_db, ratio


def _parse_mastering_config(mastering_data: dict[str, Any]) -> MasteringConfig:
    compressor_data = _mastering_section(mastering_data, "compressor")
    expander_data = _mastering_section(mastering_data, "expander")
    limiter_data = _mastering_section(mastering_data, "limiter")
    loudnorm_data = _mastering_section(mastering_data, "loudnorm")
    wav_data = _mastering_section(mastering_data, "wav")
    eq_data = _mastering_section(mastering_data, "eq")

    wav_codec = wav_data.get("codec") or None
    wav_bit_depth = _parse_int(wav_data.get("bit_depth"), 24)
    if wav_bit_depth not in (16, 24, 32):
        raise ConfigError("mastering.wav.bit_depth must be 16, 24, or 32")

    compressor_mode = _parse_compressor_mode(compressor_data, mastering_data)
    eq_enabled, eq_curve, eq_filter = _parse_eq(eq_data)

    limiter_limit_db = _parse_db_or_linear(
        limiter_data.get("limit_db", limiter_data.get("limit")),
        -1.0,
    )
    limiter_attack_ms = _parse_float(limiter_data.get("attack"), 5.0)
    limiter_release_ms = _parse_limiter_release(limiter_data)
    limiter_auto_level = bool(limiter_data.get("auto_level", limiter_data.get("level", False)))

    highpass_poles = _parse_int(mastering_data.get("highpass_poles"), 2)
    if highpass_poles not in (1, 2):
        raise ConfigError("mastering.highpass_poles must be 1 or 2")

    compressor_threshold_db, compressor_noise_floor_db, compressor_ratio = _parse_dynamics(
        compressor_data, "compressor", threshold_db=-18.0, noise_floor_db=-60.0, ratio=2.0
    )
    expander_threshold_db, expander_noise_floor_db, expander_ratio = _parse_dynamics(
        expander_data, "expander", threshold_db=-32.0, noise_floor_db=-70.0, ratio=1.25
    )

    sample_rate = _parse_int(mastering_data.get("sample_rate"), 44100)
    if sample_rate <= 0:
        raise ConfigError("mastering.sample_rate must be > 0")

    return MasteringConfig(
        enabled=bool(mastering_data.get("enabled", True)),
        validate=bool(mastering_data.get("validate", False)),
        sample_rate=sample_rate,
        highpass=_parse_float(mastering_data.get("highpass"), 20.0),
        highpass_poles=highpass_poles,
        lowpass=_parse_optional_float(mastering_data.get("lowpass")),
        compressor_threshold_db=compressor_threshold_db,
        compressor_noise_floor_db=compressor_noise_floor_db,
        compressor_ratio=compressor_ratio,
        compressor_attack_ms=_parse_float(compressor_data.get("attack"), 10.0),
        compressor_release_ms=_parse_float(compressor_data.get("release"), 120.0),
        compressor_mode=compressor_mode,
        expander_enabled=bool(expander_data.get("enabled", False)),
        expander_threshold_db=expander_threshold_db,
        expander_noise_floor_db=expander_noise_floor_db,
        expander_ratio=expander_ratio,
        expander_attack_ms=_parse_float(expander_data.get("attack"), 5.0),
        expander_release_ms=_parse_float(expander_data.get("release"), 120.0),
        eq_enabled=eq_enabled,
        eq_curve=eq_curve,
        eq_filter=eq_filter,
        limiter_limit_db=limiter_limit_db,
        limiter_attack_ms=limiter_attack_ms,
        limiter_release_ms=limiter_release_ms,
        limiter_auto_level=limiter_auto_level,
        loudnorm_integrated=_parse_float(loudnorm_data.get("I"), -14.0),
        loudnorm_true_peak=_parse_float(loudnorm_data.get("TP"), -1.0),
        loudnorm_lra=_parse_float(loudnorm_data.get("LRA"), 11.0),
        codec=mastering_data.get("codec", "libmp3lame"),
        bitrate=mastering_data.get("bitrate", "320k"),
        wav_codec=wav_codec,
        wav_bit_depth=wav_bit_depth,
    )


def _parse_optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)


def _parse_optional_bool(data: dict[str, Any], key: str) -> bool | None:
    if key not in data:
        return None
    return bool(data.get(key))


def _parse_overlay_effects(effects_data: Any) -> OverlayTextEffects | None:
    if not isinstance(effects_data, dict):
        return None
    return OverlayTextEffects(
        shadow_color=effects_data.get("shadow_color"),
        shadow_x=_parse_optional_int(effects_data.get("shadow_x")),
        shadow_y=_parse_optional_int(effects_data.get("shadow_y")),
        border_color=effects_data.get("border_color"),
        border_width=_parse_optional_int(effects_data.get("border_width")),
        box=_parse_optional_bool(effects_data, "box"),
        box_color=effects_data.get("box_color"),
        box_border=_parse_optional_int(effects_data.get("box_border")),
    )


def _parse_overlay_text(
    overlay_data: Any,
    config_dir: Path,
    ttf_fonts_dir: Path | None,
) -> OverlayTextConfig | None:
    if not isinstance(overlay_data, dict):
        return None
    text = overlay_data.get("text")
    if not isinstance(text, str) or not text.strip():
        return None
    font_value = overlay_data.get("font")
    font_path = None
    if isinstance(font_value, str) and font_value.strip():
        font_path = _resolve_path(config_dir, font_value, search_dirs=(ttf_fonts_dir,))
    return OverlayTextConfig(
        text=text,
        font=font_path,
        effects=_parse_overlay_effects(overlay_data.get("effects")),
        fontsize=int(overlay_data.get("fontsize", 48)),
        color=overlay_data.get("color", "white"),
        position=overlay_data.get("position", "(w-text_w)/2:(h-text_h)-40"),
    )


def _parse_spectrum(spectrum_data: dict[str, Any]) -> SpectrumConfig:
    return SpectrumConfig(
        waves_samples=_parse_optional_int(spectrum_data.get("waves_samples")),
        waves_width=_parse_optional_int(spectrum_data.get("waves_width")),
        waves_height=_parse_optional_int(spectrum_data.get("waves_height")),
        waves_thickness=max(1, int(spectrum_data.get("waves_thickness", 1))),
        enabled=bool(spectrum_data.get("enabled", True)),
        mode=spectrum_data.get("mode", "spectrum"),
        size=spectrum_data.get("size", "1280x200"),
        color=spectrum_data.get("color", "intensity"),
        slide=spectrum_data.get("slide", "scroll"),
        waves_mode=spectrum_data.get("waves_mode", "line"),
        waves_rate=int(spectrum_data.get("waves_rate", 30)),
        waves_color=spectrum_data.get("waves_color"),
        waves_transparent=bool(spectrum_data.get("waves_transparent", True)),
        waves_centered=bool(spectrum_data.get("waves_centered", False)),
        waves_draw=spectrum_data.get("waves_draw"),
        waves_scale=spectrum_data.get("waves_scale"),
        waves_legacy=bool(spectrum_data.get("waves_legacy", False)),
        position=spectrum_data.get("position", "0:520"),
    )


def _parse_output(output_data: Any, config_dir: Path) -> OutputConfig | None:
    if not output_data:
        return None
    return OutputConfig(
        path=_resolve_path(config_dir, _require_field(output_data, "path")),
        codec=output_data.get("codec", "libx264"),
        fps=int(output_data.get("fps", 30)),
        bitrate=output_data.get("bitrate", "4000k"),
        audio_codec=output_data.get("audio_codec", "aac"),
    )


def load_config(
    config_path: Path,
    cover_images_dir: Path | None = None,
    ttf_fonts_dir: Path | None = None,
    project_root_dir: Path | None = None,
    allow_missing_audio: bool = False,
) -> ProjectConfig:
    config_path = _resolve_config_path(config_path, project_root_dir)
    config_dir = config_path.parent

    with config_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    background_image = _resolve_path(
        config_dir,
        _require_field(data, "background_image"),
        search_dirs=(cover_images_dir,),
    )
    audio_value = data.get("audio")
    if audio_value is None and not allow_missing_audio:
        raise ConfigError("Missing required field: audio")
    audio = _resolve_path(config_dir, audio_value) if audio_value is not None else None
    lyrics = _resolve_path(config_dir, data.get("lyrics"))

    overlay = _parse_overlay_text(data.get("overlay_text"), config_dir, ttf_fonts_dir)
    spectrum = _parse_spectrum(data.get("spectrum", {}))
    output = _parse_output(data.get("output"), config_dir)

    if background_image is None or (audio is None and not allow_missing_audio):
        raise ConfigError("background_image and audio must be set")

    if output is None:
        default_path = config_dir / f"{config_path.stem}.mp4"
        output = OutputConfig(path=default_path)

    mastering_data = data.get("mastering")
    mastering = None
    if mastering_data is not None:
        if not isinstance(mastering_data, dict):
            raise ConfigError("mastering must be an object")
        mastering = _parse_mastering_config(mastering_data)

    _validate_paths(background_image, audio, lyrics, allow_missing_audio=allow_missing_audio)

    return ProjectConfig(
        background_image=background_image,
        audio=audio,
        lyrics=lyrics,
        overlay_text=overlay,
        spectrum=spectrum,
        output=output,
        mastering=mastering,
    )


def load_mastering_config(
    config_path: Path,
    project_root_dir: Path | None = None,
) -> MasteringConfig:
    config_path = _resolve_config_path(config_path, project_root_dir)
    with config_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if "mastering" in data:
        mastering_data = data.get("mastering")
    else:
        project_keys = {
            "background_image",
            "audio",
            "lyrics",
            "overlay_text",
            "spectrum",
            "output",
        }
        if any(key in data for key in project_keys):
            raise ConfigError("mastering config missing 'mastering' block")
        mastering_data = data
    if not isinstance(mastering_data, dict):
        raise ConfigError("mastering config must be an object")
    mastering = _parse_mastering_config(mastering_data)
    return mastering


def _resolve_config_path(
    raw_path: Path | str,
    project_root_dir: Path | None = None,
) -> Path:
    """Resolve the config path, falling back to project root/bundled configs if needed."""
    path = Path(raw_path)
    if path.exists():
        return path

    if not path.is_absolute():
        if project_root_dir:
            candidate = project_root_dir / path
            if candidate.exists():
                return candidate
        bundled = Path(__file__).parent / path
        if bundled.exists():
            return bundled

    raise ConfigError(f"Config file not found: {path}")


def _validate_paths(
    background: Path,
    audio: Path | None,
    lyrics: Path | None,
    allow_missing_audio: bool = False,
) -> None:
    if not background.exists():
        raise ConfigError(f"background_image does not exist: {background}")
    if audio is None:
        if not allow_missing_audio:
            raise ConfigError("audio must be set")
    elif not audio.exists():
        raise ConfigError(f"audio does not exist: {audio}")
    if lyrics and not lyrics.exists():
        raise ConfigError(f"lyrics does not exist: {lyrics}")
