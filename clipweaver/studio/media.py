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
from clipweaver.studio.projects import ProjectError, write_json

if TYPE_CHECKING:
    from pathlib import Path

    from clipweaver.studio.projects import Project

# Increase when analyze() changes, so that old results are not reused.
ANALYSIS_VERSION = 1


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
                raise ProjectError(f"Mastering fehlgeschlagen: {tail}")
            before = validate_mastered_audio(config, audio, self.ffmpeg)
            after = validate_mastered_audio(config, wav, self.ffmpeg)
            report = {"wav": f"cache/{wav.name}", "mp3": f"cache/{mp3.name}"}
            report |= {"before": _measured(before), "after": _measured(after)}
            write_json(report_file, report)
            return report

    def mux(self, video: Path, audio: Path, output: Path, audio_kbps: int) -> None:
        # Mux next to the target so that a failed run leaves no broken video behind.
        partial = output.with_name(f".{video.stem}.partial.mp4")
        try:
            result = _run(build_mux_command(self.ffmpeg, video, audio, partial, audio_kbps))
            if result.returncode != 0:
                raise ProjectError(f"FFmpeg: {result.stderr.strip()}")
            partial.replace(output)
        finally:
            partial.unlink(missing_ok=True)


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command, capture_output=True, text=True, errors="replace", check=False
        )
    except FileNotFoundError as exc:
        raise ProjectError(f"FFmpeg nicht gefunden: {command[0]}") from exc


def build_mux_command(
    ffmpeg: str, video: Path, audio: Path, output: Path, audio_kbps: int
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
        "-c:a",
        "aac",
        "-b:a",
        f"{audio_kbps}k",
        "-movflags",
        "+faststart",
        str(output),
    ]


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
