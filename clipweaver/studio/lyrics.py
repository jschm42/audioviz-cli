"""Turns lyrics in any supported format into timed lines."""

from __future__ import annotations

import json
import re
from typing import TypedDict

from clipweaver.make_ass import (
    AssgenError,
    normalize,
    parse_lrc_lines,
    parse_suno_sections,
    schedule_lines,
)

_SRT_TIME = r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})"
_SRT_RANGE = re.compile(rf"{_SRT_TIME}\s*-->\s*{_SRT_TIME}")
_MAX_LINE_SECONDS = 8.0
# The rest of a line that a cut leaves over is too short to read.
_MIN_SUBTITLE_SECONDS = 0.1


class Line(TypedDict):
    start: float
    end: float
    text: str


def timed_lines(text: str, duration: float) -> tuple[list[Line], bool]:
    """Lines with their times, and whether these came from time stamps or were estimated."""
    text = normalize(text)
    entries = parse_lrc_lines(text)
    if entries:
        ends = [start for start, _ in entries[1:]] + [duration]
        lines = [
            Line(start=start, end=min(end, start + _MAX_LINE_SECONDS, duration), text=line)
            for (start, line), end in zip(entries, ends, strict=True)
        ]
        return [line for line in lines if line["end"] > line["start"]], True
    schedule = schedule_lines(parse_suno_sections(text), duration)
    return [Line(start=start, end=end, text=line) for start, end, line in schedule], False


def import_lyrics(name: str, content: str) -> str:
    """Converts .srt, .ass and aeneas maps to LRC; other text is returned as it is."""
    suffix = name.rsplit(".", 1)[-1].lower()
    content = content.lstrip("\ufeff")
    if suffix == "srt":
        return _to_lrc(_read_srt(content))
    if suffix in ("ass", "ssa"):
        return _to_lrc(_read_ass(content))
    if suffix == "json":
        return _to_lrc(_read_aeneas(content))
    return normalize(content)


def _to_lrc(entries: list[tuple[float, str]]) -> str:
    if not entries:
        raise AssgenError("The file contains no lines with times.")
    return "\n".join(f"{lrc_tag(start)} {text}" for start, text in sorted(entries))


def lrc_tag(seconds: float) -> str:
    hundredths = round(max(0.0, seconds) * 100)
    return f"[{hundredths // 6000:02d}:{hundredths // 100 % 60:02d}.{hundredths % 100:02d}]"


def to_srt(lines: list[Line], offset: float, start: float, end: float) -> str:
    """Subtitles for the part of the song from `start` to `end`, with times relative to it."""
    blocks = []
    for line in lines:
        first = max(line["start"] + offset, start) - start
        last = min(line["end"] + offset, end) - start
        if last - first < _MIN_SUBTITLE_SECONDS:
            continue
        times = f"{_srt_time(first)} --> {_srt_time(last)}"
        blocks.append(f"{len(blocks) + 1}\n{times}\n{line['text']}\n")
    return "\n".join(blocks)


def _srt_time(seconds: float) -> str:
    whole, milliseconds = divmod(round(seconds * 1000), 1000)
    return f"{whole // 3600:02d}:{whole // 60 % 60:02d}:{whole % 60:02d},{milliseconds:03d}"


def _seconds(hours: str, minutes: str, seconds: str, fraction: str) -> float:
    return (
        int(hours) * 3600 + int(minutes) * 60 + int(seconds) + int(fraction) / 10 ** len(fraction)
    )


def _read_srt(content: str) -> list[tuple[float, str]]:
    entries = []
    for block in re.split(r"\n\s*\n", normalize(content)):
        rows = block.split("\n")
        for index, row in enumerate(rows):
            match = _SRT_RANGE.search(row)
            if match:
                text = re.sub(r"<[^>]+>", "", " ".join(rows[index + 1 :])).strip()
                if text:
                    entries.append((_seconds(*match.groups()[:4]), text))
                break
    return entries


def _read_ass(content: str) -> list[tuple[float, str]]:
    entries = []
    for row in content.splitlines():
        if not row.startswith("Dialogue:"):
            continue
        fields = row.split(":", 1)[1].split(",", 9)
        match = re.fullmatch(r"\s*(\d+):(\d{2}):(\d{2})\.(\d{1,3})\s*", fields[1])
        if len(fields) < 10 or not match:
            continue
        # make_ass escapes literal braces as \{ and \}.
        text = re.sub(r"(?<!\\)\{.*?(?<!\\)\}", "", fields[9])
        text = re.sub(r"\\[Nnh]", " ", text).replace(r"\{", "{").replace(r"\}", "}").strip()
        if text:
            entries.append((_seconds(*match.groups()), text))
    return entries


def _read_aeneas(content: str) -> list[tuple[float, str]]:
    try:
        fragments = json.loads(content)["fragments"]
        return [
            (float(fragment["begin"]), text)
            for fragment in fragments
            if (text := " ".join(fragment.get("lines") or []).strip())
        ]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise AssgenError("This is not a map.json from aeneas.") from exc
