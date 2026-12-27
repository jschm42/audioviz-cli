"""Gives lyrics their times by comparing them with the words that were heard in the song."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from functools import cache
from typing import NamedTuple

from clipweaver.make_ass import (
    LRC_TAG_RE,
    estimate_line_weight,
    normalize,
    parse_lrc_lines,
)
from clipweaver.studio.lyrics import lrc_tag

# Languages written without spaces are compared character by character.
_WORD = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]|[^\W_\u3040-\u30ff\u3400-\u9fff]+")
_APOSTROPHES = re.compile(r"['’‘`´]")
# Notes such as [Chorus] or [x2], which nobody sings.
_TAG = re.compile(r"\s*\[[^\[\]]*\]\s*")
# Below this, two words count as different.
_MIN_SIMILARITY = 0.6
# Cost of leaving the common path. Keeps a repeated line from being torn apart.
_DETOUR = 0.6
_SECONDS_PER_LETTER = 0.07
_LONGEST_WORD = 0.3  # plus the time for its letters
# Lines at the same time would hide each other.
_MIN_STEP = 0.3
_LONGEST_GUESS = 6.0


class Heard(NamedTuple):
    start: float
    end: float
    text: str


class Aligned(NamedTuple):
    text: str
    """The lyrics with a time stamp in front of each line."""
    lines: int
    guessed: list[str]
    """Lines of which nothing was heard; their times lie between those of their neighbours."""


def split_words(text: str) -> list[str]:
    return _WORD.findall(_APOSTROPHES.sub("", text.casefold()))


@cache
def _similarity(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if 2 * min(len(a), len(b)) < _MIN_SIMILARITY * (len(a) + len(b)):
        return 0.0
    ratio = SequenceMatcher(None, a, b, autojunk=False).ratio()
    return ratio if ratio >= _MIN_SIMILARITY else 0.0


def match_words(lyrics: list[str], heard: list[str]) -> dict[int, int]:
    """Best common order of both word lists: index in the lyrics -> index in what was heard."""
    columns = len(heard) + 1
    # Best score up to here when the last step was a match, and when it was a skipped word.
    matched = [float("-inf")] * columns
    skipped = [0.0] * columns
    steps: list[bytearray] = []
    for word in lyrics:
        # Short words such as "the" are everywhere and prove little.
        weight = 0.3 + 0.7 * min(1.0, len(word) / 5)
        new_matched, new_skipped = [float("-inf")] * columns, [0.0] * columns
        step = bytearray(columns)
        for column in range(1, columns):
            if similarity := _similarity(word, heard[column - 1]):
                along, across = matched[column - 1], skipped[column - 1]
                new_matched[column] = max(along, across) + weight * similarity
                step[column] |= 1 if along >= across else 0
            # Where a skipped word came from: 0 above, 1 left; plus whether that was a match.
            options = (
                skipped[column],
                matched[column] - _DETOUR,
                new_skipped[column - 1],
                new_matched[column - 1] - _DETOUR,
            )
            best = max(options)
            new_skipped[column] = best
            step[column] |= options.index(best) << 1
        matched, skipped = new_matched, new_skipped
        steps.append(step)

    pairs = {}
    row, column = len(lyrics), len(heard)
    on_match = matched[column] > skipped[column]
    while row > 0 and column > 0:
        step = steps[row - 1][column]
        if on_match:
            pairs[row - 1] = column - 1
            on_match = bool(step & 1)
            row, column = row - 1, column - 1
        else:
            origin = step >> 1
            on_match = origin in (1, 3)
            row, column = (row - 1, column) if origin < 2 else (row, column - 1)
    return pairs


def _rows(text: str) -> list[str]:
    """The lyrics without times; lines that a .lrc file lists once for several times are repeated."""
    rows = normalize(text).split("\n")
    if any(len(LRC_TAG_RE.findall(row)) > 1 for row in rows):
        return [line for _, line in parse_lrc_lines(normalize(text))]
    return [LRC_TAG_RE.sub("", row).strip() for row in rows]


def _without_tags(row: str) -> str:
    """What is sung of a row, empty if it only consists of tags."""
    if not _TAG.search(row):
        return row
    sung = _TAG.sub(" ", row).strip()
    return sung if split_words(sung) else ""


def _line_starts(
    lines: list[str], heard: list[Heard], duration: float
) -> tuple[list[float | None], list[float]]:
    """Start of each line, None if nothing of it was heard, and where each line ends at least."""
    # A heard piece can hold several words, for example "well-known".
    pieces = [(word, entry) for entry in heard for word in split_words(entry.text)]
    words = [(word, index) for index, line in enumerate(lines) for word in split_words(line)]
    pairs = match_words([word for word, _ in words], [word for word, _ in pieces])

    starts: list[float | None] = [None] * len(lines)
    ends = [0.0] * len(lines)
    missing = [0] * len(lines)  # letters before the first heard word of the line
    for position, (word, line) in enumerate(words):
        if position in pairs:
            entry = pieces[pairs[position]][1]
            if starts[line] is None:
                # After a pause, the recognition lets the first word begin much too early, but it
                # knows well when the word ends.
                longest = _LONGEST_WORD + _SECONDS_PER_LETTER * len(word)
                starts[line] = max(entry.start, entry.end - longest)
            ends[line] = min(entry.end, duration)
        elif starts[line] is None:
            missing[line] += len(word) + 1
    # The first word was not heard: the line began a little earlier, but after the line before.
    for line, start in enumerate(starts):
        if start is not None and missing[line]:
            before = max(ends[:line], default=0.0)
            starts[line] = max(min(before, start), start - missing[line] * _SECONDS_PER_LETTER)
    return starts, ends


def _fill_gaps(
    lines: list[str], starts: list[float | None], ends: list[float], duration: float
) -> list[float]:
    """Spreads lines that were not heard over the time between their neighbours."""
    filled: list[float] = []
    index = 0
    while index < len(lines):
        if (start := starts[index]) is not None:
            filled.append(start)
            index += 1
            continue
        stop = next((i for i in range(index, len(lines)) if starts[i] is not None), len(lines))
        begin = ends[index - 1] if index else 0.0
        limit = duration if stop == len(lines) else starts[stop]
        weights = [estimate_line_weight(line) for line in lines[index:stop]]
        # Lines are rather sung together than spread over a long solo.
        room = min(max(0.0, limit - begin), _LONGEST_GUESS * len(weights))
        # Before the first heard line, they belong close to it.
        time = begin if index else limit - room
        for weight in weights:
            filled.append(time)
            time += room * weight / sum(weights)
        index = stop
    return filled


def align(text: str, heard: list[Heard], duration: float, offset: float = 0) -> Aligned:
    """`offset` is what the project adds to all times when it shows the lyrics."""
    rows = _rows(text)
    sung = [_without_tags(row) for row in rows]
    places = [i for i, line in enumerate(sung) if line]
    lines = [sung[place] for place in places]
    starts, ends = _line_starts(lines, heard, duration)
    if lines and not any(start is not None for start in starts):
        raise ValueError("The text does not match what is heard in the song.")
    times = _fill_gaps(lines, starts, ends, duration)
    latest = duration - _MIN_STEP * len(times)
    previous = -_MIN_STEP
    for index, (place, time) in enumerate(zip(places, times, strict=True)):
        # Room is left for the lines that follow, so that none starts after the end.
        time = max(min(time, latest + _MIN_STEP * index), previous + _MIN_STEP)
        previous = time
        rows[place] = f"{lrc_tag(time - offset)} {sung[place]}"
    guessed = [line for line, start in zip(lines, starts, strict=True) if start is None]
    return Aligned("\n".join(rows), len(lines), guessed)
