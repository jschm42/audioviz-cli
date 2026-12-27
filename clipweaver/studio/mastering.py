"""The mastering block of a project: its default values and their check."""

from __future__ import annotations

from typing import Any

from clipweaver.config import MasteringConfig, _parse_mastering_config


def check_mastering(value: dict[str, Any]) -> None:
    """Raises ValueError for settings that the command line would refuse too."""
    try:
        _parse_mastering_config(value)
    except TypeError as exc:
        raise ValueError(str(exc)) from exc


def default_mastering() -> dict[str, Any]:
    """The mastering block of the command line configs with all defaults written out."""
    m = MasteringConfig()
    return {
        "enabled": False,
        "sample_rate": m.sample_rate,
        "highpass": m.highpass,
        "highpass_poles": m.highpass_poles,
        "lowpass": m.lowpass,
        "compressor": {
            "mode": m.compressor_mode,
            "threshold": m.compressor_threshold_db,
            "noise_floor": m.compressor_noise_floor_db,
            "ratio": m.compressor_ratio,
            "attack": m.compressor_attack_ms,
            "release": m.compressor_release_ms,
        },
        "expander": {
            "enabled": m.expander_enabled,
            "threshold": m.expander_threshold_db,
            "noise_floor": m.expander_noise_floor_db,
            "ratio": m.expander_ratio,
            "attack": m.expander_attack_ms,
            "release": m.expander_release_ms,
        },
        "eq": {
            "enabled": m.eq_enabled,
            "curve": [{"freq": freq, "gain": gain} for freq, gain in m.eq_curve],
        },
        "limiter": {
            "limit_db": m.limiter_limit_db,
            "attack": m.limiter_attack_ms,
            "release": m.limiter_release_ms,
            "auto_level": m.limiter_auto_level,
        },
        "loudnorm": {
            "I": m.loudnorm_integrated,
            "TP": m.loudnorm_true_peak,
            "LRA": m.loudnorm_lra,
        },
        "codec": m.codec,
        "bitrate": m.bitrate,
        "wav": {"codec": m.wav_codec, "bit_depth": m.wav_bit_depth},
    }
