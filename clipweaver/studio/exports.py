"""Finished videos: the whole song or Shorts of it, optionally with the lyrics as SRT."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

from clipweaver.studio.lyrics import timed_lines, to_srt
from clipweaver.studio.projects import MAX_SHORT_SECONDS, ProjectError, slugify, unused_path

if TYPE_CHECKING:
    from pathlib import Path

    from clipweaver.studio.projects import Project
    from clipweaver.studio.settings import Studio


class ShortCut(BaseModel):
    """The part of the song that the browser draws, already rounded to whole frames."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    number: int = Field(ge=1, le=99)
    start: float = Field(ge=0)
    seconds: float = Field(gt=0, le=MAX_SHORT_SECONDS)


class ExportBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    short: ShortCut | None = None


@dataclass(frozen=True)
class _Running:
    video: Path  # without sound
    project_id: str
    short: ShortCut | None


class Exports:
    def __init__(self, studio: Studio, work_dir: Path) -> None:
        self._studio = studio  # its store and media change with the settings
        self._work_dir = work_dir
        self._running: dict[str, _Running] = {}

    def list(self, project_id: str) -> list[dict[str, Any]]:
        files = list((self._studio.store.folder(project_id) / "exports").glob("[!.]*.mp4"))
        files.sort(key=lambda file: file.stat().st_mtime, reverse=True)
        return [
            {
                "name": f.name,
                "path": str(f),
                "bytes": f.stat().st_size,
                "created": f.stat().st_mtime,
                "srt": srt.name if (srt := f.with_suffix(".srt")).is_file() else None,
            }
            for f in files
        ]

    def delete(self, project_id: str, name: str) -> None:
        video = self._studio.store.file(project_id, f"exports/{name}")
        try:
            video.unlink()
            video.with_suffix(".srt").unlink(missing_ok=True)
        except OSError as exc:
            raise ProjectError(f"{name} is in use.") from exc

    def start(self, project_id: str, short: ShortCut | None) -> str:
        if self._studio.store.load(project_id).audio is None:
            raise ProjectError("The project has no song yet.")
        export_id = uuid.uuid4().hex
        video = self._work_dir / f"{export_id}.mp4"
        video.touch()
        self._running[export_id] = _Running(video, project_id, short)
        return export_id

    def video(self, export_id: str) -> Path | None:
        """The unfinished video, or None if there is no such export."""
        running = self._running.get(export_id)
        return running and running.video

    def finish(self, export_id: str) -> Path:
        """Adds the sound and returns the finished video."""
        running = self._running[export_id]
        short = running.short
        try:
            project = self._studio.store.load(running.project_id)
            folder = self._studio.store.folder(running.project_id)
            song = self._studio.store.file(running.project_id, project.audio)
            subtitles = self._subtitles(project, song, folder / "cache", short)
            audio = song
            if project.mastering_config().enabled:
                audio = folder / self._studio.media.master(project, song, folder / "cache")["wav"]
            name = slugify(project.export.filename or project.title, "video")
            if short:
                name = f"{name}-short-{short.number}"
            (folder / "exports").mkdir(exist_ok=True)
            output = unused_path(folder / "exports" / f"{name}.mp4")
            part = (short.start, short.seconds) if short else None
            kbps = project.export.audio_kbps
            self._studio.media.mux(running.video, audio, output, kbps, part, project.rights)
            if subtitles:
                output.with_suffix(".srt").write_text(subtitles, encoding="utf-8", newline="\n")
            return output
        finally:
            self.cancel(export_id)

    def cancel(self, export_id: str) -> None:
        self._running.pop(export_id).video.unlink(missing_ok=True)

    def _subtitles(self, project: Project, song: Path, cache: Path, short: ShortCut | None) -> str:
        """Also for a project that does not show its lyrics, because then they help the most."""
        if not project.export.srt or not project.lyrics.text.strip():
            return ""
        duration = self._studio.media.analysis(song, project.canvas.fps, cache).duration
        lines, _ = timed_lines(project.lyrics.text, duration)
        start = short.start if short else 0.0
        end = start + short.seconds if short else duration
        return to_srt(lines, project.lyrics.offset, start, end)
