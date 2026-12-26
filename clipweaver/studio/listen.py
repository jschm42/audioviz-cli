"""Finds the times of lyrics in the background. The speech recognition runs on this computer."""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from clipweaver.studio.align import Heard, align
from clipweaver.studio.analysis import AnalysisError, decode_mono
from clipweaver.studio.media import fingerprint, remove_others
from clipweaver.studio.projects import ProjectError, write_json

if TYPE_CHECKING:
    from pathlib import Path

    import numpy as np

SAMPLE_RATE = 16_000  # what Whisper expects
# Name and size of the download in megabytes.
MODELS = {
    "tiny": 75,
    "base": 145,
    "small": 480,
    "medium": 1500,
    "large-v3-turbo": 1600,
    "large-v3": 3100,
}
NOT_INSTALLED = (
    "Die Spracherkennung ist nicht installiert. Führe „poetry install --all-extras“ aus "
    "und starte das Studio neu."
)


class _Cancelled(Exception):  # noqa: N818 - not an error, the user stopped it
    pass


@dataclass
class Job:
    text: str
    model: str
    state: str = "waiting"  # then downloading, loading, listening, done, failed
    progress: float = 0
    message: str = ""
    result: dict[str, Any] = field(default_factory=dict)
    cancelled: bool = False


def _model_folder(name: str) -> str | None:
    """Where the model is on this computer. Does not use the network."""
    from faster_whisper import download_model

    try:
        return download_model(name, local_files_only=True)
    except Exception:  # noqa: BLE001 - the library raises different errors for incomplete files
        return None


def available_models() -> dict[str, Any]:
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return {"installed": False, "message": NOT_INSTALLED, "models": []}
    models = [
        {"id": name, "megabytes": size, "stored": _model_folder(name) is not None}
        for name, size in MODELS.items()
    ]
    return {"installed": True, "message": "", "models": models}


def recognize(samples: np.ndarray, job: Job, language: str | None) -> list[Heard]:
    try:
        from faster_whisper import WhisperModel, download_model
    except ImportError as exc:
        raise ProjectError(NOT_INSTALLED) from exc

    folder = _model_folder(job.model)
    if folder is None:
        job.state = "downloading"
        try:
            folder = download_model(job.model)
        except Exception as exc:  # network, disk or server problems, each with its own error
            raise ProjectError(f"Das Modell ließ sich nicht herunterladen: {exc}") from exc
    if job.cancelled:
        raise _Cancelled
    job.state = "loading"
    # Leaves half of the processor to the browser and other programs.
    threads = max(1, (os.cpu_count() or 2) // 2)
    model = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=threads)
    job.state = "listening"
    segments, _ = model.transcribe(
        samples,
        language=language,
        word_timestamps=True,
        # Songs repeat themselves; with its own text as a hint the model gets stuck in a loop.
        condition_on_previous_text=False,
        # Many songs start with an instrumental part.
        language_detection_segments=4,
    )
    heard = []
    duration = len(samples) / SAMPLE_RATE
    for segment in segments:  # the work happens while they are read
        if job.cancelled:
            raise _Cancelled
        heard += [Heard(float(w.start), float(w.end), w.word) for w in segment.words or []]
        job.progress = min(1.0, segment.end / duration)
    return heard


class Listener:
    """One job per project; they run one after the other."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._changes = threading.Lock()
        self._working = threading.Lock()

    def start(
        self,
        project_id: str,
        audio: Path,
        cache: Path,
        ffmpeg: str,
        *,
        text: str,
        model: str,
        language: str | None,
        offset: float,
    ) -> dict[str, Any]:
        if model not in MODELS:
            raise ProjectError(f"Unbekanntes Modell: {model}")
        job = Job(text, model)
        with self._changes:
            if old := self._jobs.get(project_id):
                old.cancelled = True
            self._jobs[project_id] = job

        def work() -> None:
            with self._working:
                try:
                    if job.cancelled:
                        return
                    heard, duration = _heard(audio, cache, ffmpeg, job, language)
                    result = align(text, heard, duration, offset)
                    job.result = result._asdict()
                    job.state = "done"
                except _Cancelled:
                    return
                except (ProjectError, AnalysisError, ValueError) as exc:
                    job.state, job.message = "failed", str(exc)
                except Exception as exc:  # noqa: BLE001 - otherwise the page would wait forever
                    job.state, job.message = "failed", f"Spracherkennung fehlgeschlagen: {exc}"

        threading.Thread(target=work, daemon=True).start()
        return self.status(project_id)

    def status(self, project_id: str) -> dict[str, Any]:
        job = self._jobs.get(project_id)
        if job is None:
            return {"state": "none"}
        return {
            "state": job.state,
            "progress": job.progress,
            "message": job.message,
            "model": job.model,
            "source": job.text,
            "result": job.result or None,
        }

    def forget(self, project_id: str) -> None:
        """Stops the job, or clears away its result."""
        with self._changes:
            if job := self._jobs.pop(project_id, None):
                job.cancelled = True


def _heard(
    audio: Path, cache: Path, ffmpeg: str, job: Job, language: str | None
) -> tuple[list[Heard], float]:
    """Listening takes long, so the words are kept for the next change of the text."""
    key = fingerprint(audio, [job.model, language])
    file = cache / f"words-{key}.json"
    if file.is_file():
        stored = json.loads(file.read_text(encoding="utf-8"))
        return [Heard(*word) for word in stored["words"]], stored["duration"]
    samples = decode_mono(audio, ffmpeg, SAMPLE_RATE)
    heard = recognize(samples, job, language)
    duration = len(samples) / SAMPLE_RATE
    if not heard:
        raise ProjectError("Im Song war kein Gesang zu erkennen.")
    cache.mkdir(exist_ok=True)
    remove_others(cache, "words-*", key)
    write_json(file, {"duration": duration, "words": heard})
    return heard, duration
