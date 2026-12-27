"""Audio work for a project: analysis, mastering and the final mux."""

from __future__ import annotations

import hashlib
import json
import subprocess
import threading
from typing import TYPE_CHECKING, Any

import numpy as np

from clipweaver.mastering import (
    analyze_loudnorm_stats,
    build_mastering_command,
    validate_mastered_audio,
)
from clipweaver.studio.analysis import (
    FRAME_STRIDE,
    SCALARS,
    SPECTRUM_BINS,
    WAVEFORM_POINTS,
    Analysis,
    analyze,
    decode_mono,
)
from clipweaver.studio.metadata import mp4_tags, xmp_box
from clipweaver.studio.projects import ProjectError, Rights, write_json

if TYPE_CHECKING:
    from pathlib import Path

    from clipweaver.studio.projects import Project

# Increase when analyze() changes, so that old results are not reused.
ANALYSIS_VERSION = 1
# A cut in the middle of a song would click and end abruptly.
FADE_IN_SECONDS = 0.05
FADE_OUT_SECONDS = 0.5
# What YouTube recommends for videos, whatever the song or the mastering uses.
EXPORT_SAMPLE_RATE = 48000


class Media:
    """Runs one expensive audio job at a time and keeps the results in the cache folder."""

    def __init__(self, ffmpeg: str) -> None:
        self.ffmpeg = ffmpeg
        self._lock = threading.Lock()

    def analysis(self, audio: Path, fps: int, cache: Path) -> Analysis:
        key = fingerprint(audio, ANALYSIS_VERSION)
        file = cache / f"analysis-{fps}-{key}.npz"
        with self._lock:
            if file.is_file():
                with np.load(file) as stored:
                    return Analysis(fps, float(stored["duration"]), stored["frames"])
            result = analyze(decode_mono(audio, self.ffmpeg), fps)
            cache.mkdir(exist_ok=True)
            remove_others(cache, f"analysis-{fps}-*", key)
            np.savez(file, duration=result.duration, frames=result.frames)
            return result

    def master(self, project: Project, audio: Path, cache: Path) -> dict[str, Any]:
        """Masters the song unless that was already done with the same settings."""
        config = project.mastering_config()
        settings = {k: v for k, v in project.mastering.items() if k not in ("enabled", "validate")}
        key = fingerprint(audio, settings)
        wav, mp3 = cache / f"mastered-{key}.wav", cache / f"mastered-{key}.mp3"
        report_file = cache / f"mastered-{key}.json"
        with self._lock:
            if report_file.is_file() and wav.is_file():
                return json.loads(report_file.read_text(encoding="utf-8"))
            cache.mkdir(exist_ok=True)
            remove_others(cache, "mastered-*", key)
            stats = analyze_loudnorm_stats(config, audio, self.ffmpeg)
            command = build_mastering_command(config, audio, mp3, wav, self.ffmpeg, stats)
            result = _run(command)
            if result.returncode != 0:
                tail = "\n".join(result.stderr.strip().splitlines()[-4:])
                raise ProjectError(f"Mastering failed: {tail}")
            before = validate_mastered_audio(config, audio, self.ffmpeg)
            after = validate_mastered_audio(config, wav, self.ffmpeg)
            report = {"wav": f"cache/{wav.name}", "mp3": f"cache/{mp3.name}"}
            report |= {"before": _measured(before), "after": _measured(after)}
            write_json(report_file, report)
            return report

    def mux(
        self,
        video: Path,
        audio: Path,
        output: Path,
        audio_kbps: int,
        part: tuple[float, float] | None = None,
        rights: Rights | None = None,
    ) -> None:
        """Adds the sound, or only the `part` of it that begins at a second and lasts some."""
        rights = rights or Rights()
        # Mux next to the target so that a failed run leaves no broken video behind.
        partial = output.with_name(f".{video.stem}.partial.mp4")
        try:
            tags = mp4_tags(rights)
            command = build_mux_command(self.ffmpeg, video, audio, partial, audio_kbps, part, tags)
            result = _run(command)
            if result.returncode != 0:
                raise ProjectError(f"FFmpeg: {result.stderr.strip()}")
            with partial.open("ab") as file:
                file.write(xmp_box(rights))
            partial.replace(output)
        finally:
            partial.unlink(missing_ok=True)


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command, capture_output=True, text=True, errors="replace", check=False
        )
    except FileNotFoundError as exc:
        raise ProjectError(f"FFmpeg not found: {command[0]}") from exc


def build_mux_command(
    ffmpeg: str,
    video: Path,
    audio: Path,
    output: Path,
    audio_kbps: int,
    part: tuple[float, float] | None = None,
    tags: dict[str, str] | None = None,
) -> list[str]:
    return [
        ffmpeg,
        "-y",
        "-v",
        "error",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        *(["-af", _part_filter(*part)] if part else []),
        "-c:a",
        "aac",
        "-b:a",
        f"{audio_kbps}k",
        "-ar",
        str(EXPORT_SAMPLE_RATE),
        *(arg for name, text in (tags or {}).items() for arg in ("-metadata", f"{name}={text}")),
        "-movflags",
        "+faststart",
        str(output),
    ]


def _part_filter(start: float, seconds: float) -> str:
    """Cuts after decoding, because jumping inside an MP3 file is not exact."""
    fade_out = max(0.0, seconds - FADE_OUT_SECONDS)
    return (
        f"atrim=start={start:.6f}:duration={seconds:.6f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:d={FADE_IN_SECONDS},afade=t=out:st={fade_out:.6f}:d={FADE_OUT_SECONDS}"
    )


def song_info(analysis: Analysis) -> dict[str, Any]:
    return {
        "duration": analysis.duration,
        "fps": analysis.fps,
        "frameCount": analysis.frame_count,
        "layout": {
            "stride": FRAME_STRIDE,
            "scalars": SCALARS,
            "spectrum": SPECTRUM_BINS,
            "waveform": WAVEFORM_POINTS,
        },
    }


def _measured(result: dict[str, Any]) -> dict[str, Any]:
    names = {
        "integrated": "measured_integrated_lufs",
        "true_peak": "measured_true_peak_dbtp",
        "lra": "measured_lra_lu",
    }
    values = {short: result[long] for short, long in names.items()}
    return values | {f"{short}_ok": result[f"{short}_ok"] for short in names}


def fingerprint(audio: Path, settings: Any) -> str:
    stat = audio.stat()
    text = json.dumps([audio.name, stat.st_size, stat.st_mtime_ns, settings], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def remove_others(cache: Path, pattern: str, key: str) -> None:
    for file in cache.glob(pattern):
        if key not in file.name:
            try:
                file.unlink()
            except OSError:  # still being played by a browser; removed next time
                continue
