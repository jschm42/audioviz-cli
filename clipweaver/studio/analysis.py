"""Per-frame audio features shared by the live preview and the export."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from pathlib import Path

SAMPLE_RATE = 44100
FFT_SIZE = 2048
SPECTRUM_BINS = 64
WAVEFORM_POINTS = 128
# Order matters: the browser reads these by position.
SCALARS = ("level", "bass", "mid", "treble", "onset", "beat")
FRAME_STRIDE = len(SCALARS) + SPECTRUM_BINS + WAVEFORM_POINTS

BANDS_HZ = {"bass": (20, 160), "mid": (160, 2500), "treble": (2500, 14000)}
MIN_BEAT_GAP_SEC = 0.2
BEAT_DECAY_SEC = 0.18
_CHUNK_FRAMES = 1024


class AnalysisError(RuntimeError):
    """Raised when the audio cannot be decoded."""


@dataclass
class Analysis:
    fps: int
    duration: float
    frames: np.ndarray  # float32, shape (frame_count, FRAME_STRIDE)

    @property
    def frame_count(self) -> int:
        return len(self.frames)


def decode_mono(
    audio_path: Path, ffmpeg_binary: str = "ffmpeg", sample_rate: int = SAMPLE_RATE
) -> np.ndarray:
    command = [
        ffmpeg_binary,
        "-v",
        "error",
        "-i",
        str(audio_path),
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-f",
        "f32le",
        "-",
    ]
    try:
        result = subprocess.run(command, capture_output=True, check=True)
    except FileNotFoundError as exc:
        raise AnalysisError(f"ffmpeg not found: {ffmpeg_binary}") from exc
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.decode(errors="replace").strip()
        raise AnalysisError(f"Could not decode {audio_path}: {message}") from exc
    samples = np.frombuffer(result.stdout, dtype=np.float32)
    if samples.size == 0:
        raise AnalysisError(f"No audio samples in {audio_path}")
    return samples


def analyze(samples: np.ndarray, fps: int, sample_rate: int = SAMPLE_RATE) -> Analysis:
    duration = len(samples) / sample_rate
    frame_count = max(1, int(np.ceil(duration * fps)))
    half = FFT_SIZE // 2
    padded = np.pad(samples, (half, FFT_SIZE + sample_rate // fps))
    # Each window is centered on the middle of the time the frame is visible.
    starts = np.round((np.arange(frame_count) + 0.5) * sample_rate / fps).astype(np.int64)

    freqs = np.fft.rfftfreq(FFT_SIZE, 1 / sample_rate)
    edges = np.geomspace(40, 16000, SPECTRUM_BINS + 1)
    lows = np.searchsorted(freqs, edges[:-1])
    highs = np.maximum(np.searchsorted(freqs, edges[1:]), lows + 1)
    window = np.hanning(FFT_SIZE).astype(np.float32)
    wave_index = np.linspace(0, FFT_SIZE - 1, WAVEFORM_POINTS).astype(int)

    rms = np.empty(frame_count, np.float32)
    flux = np.zeros(frame_count, np.float32)
    bands = {name: np.empty(frame_count, np.float32) for name in BANDS_HZ}
    spectrum = np.empty((frame_count, SPECTRUM_BINS), np.float32)
    waveform = np.empty((frame_count, WAVEFORM_POINTS), np.float32)
    previous = np.zeros((1, len(freqs)), np.float32)

    for begin in range(0, frame_count, _CHUNK_FRAMES):
        part = slice(begin, min(begin + _CHUNK_FRAMES, frame_count))
        blocks = padded[starts[part, None] + np.arange(FFT_SIZE)]
        magnitude = np.abs(np.fft.rfft(blocks * window, axis=1)).astype(np.float32)
        rms[part] = np.sqrt(np.mean(blocks**2, axis=1))
        waveform[part] = blocks[:, wave_index]
        for name, (low, high) in BANDS_HZ.items():
            selected = (freqs >= low) & (freqs < high)
            bands[name][part] = np.sqrt(np.mean(magnitude[:, selected] ** 2, axis=1))
        for index, (low, high) in enumerate(zip(lows, highs, strict=True)):
            spectrum[part, index] = magnitude[:, low:high].max(axis=1)
        compressed = np.log1p(magnitude)
        rises = np.diff(np.vstack([previous, compressed]), axis=0)
        flux[part] = np.maximum(rises, 0).mean(axis=1)
        previous = compressed[-1:]

    decibels = 20 * np.log10(np.maximum(spectrum, 1e-6))
    top = np.percentile(decibels, 99.5)
    spectrum = np.clip((decibels - top + 60) / 60, 0, 1)

    onset = _normalize(flux)
    scalars = np.stack(
        [
            _normalize(rms),
            *(_normalize(bands[name]) for name in BANDS_HZ),
            onset,
            _beat_envelope(onset, fps),
        ],
        axis=1,
    )
    frames = np.hstack([scalars, spectrum, np.clip(waveform, -1, 1)]).astype(np.float32)
    return Analysis(fps=fps, duration=duration, frames=frames)


def _normalize(values: np.ndarray) -> np.ndarray:
    peak = float(np.percentile(values, 99.5)) or float(values.max())
    if peak <= 1e-9:
        return np.zeros_like(values)
    return np.clip(values / peak, 0, 1)


def _beat_envelope(onset: np.ndarray, fps: int) -> np.ndarray:
    """Pulse that jumps to 1 on strong onsets and decays; not a tempo tracker."""
    reach = max(1, int(fps * 0.75))
    kernel = np.ones(2 * reach + 1)
    weight = np.convolve(np.ones(len(onset)), kernel)[reach:-reach]
    local_mean = np.convolve(onset, kernel)[reach:-reach] / weight
    left = np.concatenate([[0], onset[:-1]])
    right = np.concatenate([onset[1:], [0]])
    is_peak = (onset > left) & (onset >= right) & (onset > local_mean * 1.5 + 0.08)

    envelope = np.zeros(len(onset), np.float32)
    decay = np.exp(-1 / (BEAT_DECAY_SEC * fps))
    gap = MIN_BEAT_GAP_SEC * fps
    last_beat, value = -gap, 0.0
    for index, peak in enumerate(is_peak):
        value *= decay
        if peak and index - last_beat >= gap:
            last_beat, value = index, 1.0
        envelope[index] = value
    return envelope
