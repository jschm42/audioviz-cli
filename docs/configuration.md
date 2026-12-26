# Configuration of the command line

`clipweaver render` and `clipweaver batch` read JSON files. Relative paths are resolved from the
folder of the JSON file.

- [Project file](#project-file)
- [Text overlay](#text-overlay)
- [Waveform/spectrum settings](#waveformspectrum-settings)
- [Output](#output)
- [Mastering](#mastering-optional-wav-pre-processing)
- [Loudness validation](#loudness-validation)
- [Global configuration](#global-configuration)

## Project file

```json
{
  "background_image": "background.jpg",
  "audio": "song.mp3",
  "lyrics": "lyrics.ass",
  "overlay_text": {
    "text": "My Song Title",
    "fontsize": 48,
    "color": "white",
    "position": "(w-text_w)/2:(h-text_h)-40"
  },
  "spectrum": {
    "enabled": true,
    "mode": "spectrum",
    "size": "1280x200",
    "color": "intensity",
    "slide": "scroll",
    "position": "0:520"
  },
  "output": {
    "path": "output.mp4",
    "codec": "libx264",
    "fps": 30,
    "bitrate": "4000k",
    "audio_codec": "aac"
  }
}
```

- `background_image` (required): path to a PNG or JPEG file
- `audio` (required): path to an MP3 or WAV file; can be left out in a batch template
- `lyrics`: path to an `.ass` or `.srt` file
- `overlay_text`, `spectrum`, `output`, `mastering`: see below

The video is always 1280 × 720. Other sizes are available in the [studio](studio.md).

## Text overlay

The overlay is only rendered when `overlay_text.text` is a non-empty string. You can
set font size, color, position, and optionally provide a font file (relative paths
are resolved from the JSON config file).

Example:

```json
{
  "overlay_text": {
    "text": "My Song Title",
    "font": "MyFont.ttf",
    "fontsize": 48,
    "color": "white",
    "position": "(w-text_w)/2:(h-text_h)-40",
    "effects": {
      "shadow_color": "black",
      "shadow_x": 2,
      "shadow_y": 2,
      "border_color": "black",
      "border_width": 2,
      "box": true,
      "box_color": "black@0.4",
      "box_border": 8
    }
  }
}
```

## Waveform/spectrum settings

The `spectrum` block controls the audio visualization that is layered on top of the
background. The spectrum background is keyed out (black becomes transparent), so only
the waveform/spectrum itself is visible.

Available fields (all optional):

- `enabled` (bool): enable/disable the visualization (default: `true`)
- `mode` (string): `spectrum` (scrolling spectrogram) or `waves` (waveform line)
- `size` (string): output size of the visualization, e.g. `1280x200`
- `color` (string): FFmpeg `showspectrum` color mode, e.g. `intensity` (only used for `spectrum`)
- `slide` (string): FFmpeg `showspectrum` slide mode, e.g. `scroll` (only used for `spectrum`)
- `waves_mode` (string): FFmpeg `showwaves` draw mode, e.g. `line` (only used for `waves`)
- `waves_rate` (int): output fps for `showwaves` (lower values look calmer)
- `waves_samples` (int, optional): samples per frame for `showwaves` (higher values look smoother)
- `waves_color` (string, optional): waveform color for `showwaves`, e.g. `white`
- `waves_transparent` (bool): if `true`, key out black so only the wave is visible
- `waves_width` (int, optional): override waveform width (uses `size` if unset)
- `waves_height` (int, optional): override waveform height (uses `size` if unset)
- `waves_thickness` (int): line thickness multiplier (values > 1 use a blur pass)
- `waves_draw` (string, optional): `scale` or `full` draw mode for `showwaves` (default: `full`)
- `waves_scale` (string, optional): amplitude scale for `showwaves` (`lin`, `log`, `sqrt`, `cbrt`, default: `sqrt`)
- `waves_legacy` (bool): use the original `showwaves` settings for compatibility (still uses `waves_rate`)
- `position` (string): overlay position in FFmpeg `x:y` syntax (default: `0:520`); in `waves` mode
  the waveform is always centered at the bottom

Example:

```json
{
  "spectrum": {
    "enabled": true,
    "mode": "spectrum",
    "size": "1280x200",
    "color": "intensity",
    "slide": "scroll",
    "position": "0:520"
  }
}
```

Waveform example:

```json
{
  "spectrum": {
    "enabled": true,
    "mode": "waves",
    "waves_legacy": false,
    "waves_mode": "p2p",
    "waves_rate": 15,
    "waves_samples": 4,
    "waves_thickness": 1,
    "waves_color": "#8A2A2A",
    "waves_width": 700,
    "waves_height": 100,
    "waves_transparent": true
  }
}
```

## Output

- `path` (string): output file (required if there is an `output` block). Without the block, the
  video gets the name of the JSON file and is written next to it.
- `codec` (string): video codec (default: `libx264`)
- `fps` (int): frame rate (default: `30`)
- `bitrate` (string): video bitrate (default: `4000k`)
- `audio_codec` (string): audio codec (default: `aac`)

## Mastering (optional WAV pre-processing)

Mastering pre-processes a WAV file into `*_mastered.mp3` and `*_mastered.wav`. The
WAV output is used for the video render. If the audio input is not WAV, mastering is
skipped even if enabled. The default WAV output is 24-bit PCM (`pcm_s24le`),
configurable via the `wav` block.

The built-in mastering chain follows these steps:

- Resample to 44.1 kHz (default)
- DC offset removal (highpass, default 20 Hz, 2 poles)
- Very light compression (compand: threshold -18 dB, noise floor -60 dB, ratio 2:1)
- Optional downward expander (disabled unless `expander.enabled` is true)
- Optional EQ curve (disabled unless `eq.enabled` is true)
- Hard limiter (limit -1.0 dB, release 10 ms, no auto level)
- Two-pass loudness normalization (I=-14 LUFS, TP=-1.0 dB, LRA=11)

Example:

```json
{
  "mastering": {
    "enabled": true,
    "sample_rate": 44100,
    "highpass": 20,
    "highpass_poles": 2,
    "compressor": {
      "mode": "compand",
      "threshold": "-18dB",
      "noise_floor": "-60dB",
      "ratio": 2,
      "attack": 10,
      "release": 120
    },
    "expander": {
      "enabled": false,
      "threshold": "-32dB",
      "noise_floor": "-70dB",
      "ratio": 1.25,
      "attack": 5,
      "release": 120
    },
    "eq": {
      "enabled": true,
      "curve": [
        {"freq": 30, "gain": -24},
        {"freq": 40, "gain": -6},
        {"freq": 80, "gain": -2},
        {"freq": 120, "gain": -1},
        {"freq": 180, "gain": 0},
        {"freq": 200, "gain": 0}
      ]
    },
    "limiter": {
      "limit_db": -1.0,
      "attack": 5,
      "release": 10,
      "auto_level": false
    },
    "loudnorm": {
      "I": -14,
      "TP": -1.0,
      "LRA": 11
    },
    "codec": "libmp3lame",
    "bitrate": "320k",
    "wav": {
      "codec": "pcm_s24le",
      "bit_depth": 24
    }
  }
}
```

## Loudness validation

After mastering, ClipWeaver can measure the result with FFmpeg's `ebur128` filter and compare it
with the targets in the `loudnorm` block. Set `"validate": true` in the `mastering` block or pass
`--validate` to `render`, `batch`, `master` or `master-batch`.

| Value | Allowed difference |
|---|---|
| Integrated loudness | ±0.5 LUFS |
| True peak | at most 0.1 dB above the target |
| Loudness range | ±1 LU |

```text
Metric              | Target   | Measured | Status
------              | ------   | -------- | ------
Integrated LUFS     | -14 LUFS | -14.01   | OK
True Peak (dBTP)    | -1 dBTP  | -10.25   | OK
Loudness Range (LU) | 11 LU    | 0.3      | FAIL
```

A `FAIL` is only reported; the files are kept and the video is still rendered.

## Global configuration

You can optionally set ffmpeg/ffprobe paths in a global config at `~/.clipweaver/config.json`:

```json
{
  "ffmpeg": "/usr/local/bin/ffmpeg",
  "ffprobe": "/usr/local/bin/ffprobe",
  "cover_images_dir": "/path/to/covers",
  "ttf_fonts_dir": "/path/to/fonts",
  "project_root_dir": "/path/to/projects"
}
```

Use `--app-config /path/to/config.json` to point to a different file. Relative paths in this file are resolved relative to the config file itself. If you pass a relative path to `--app-config`, it is looked up in the current directory first and then inside the `clipweaver/` package (so `--app-config config.json` finds `clipweaver/config.json`). Leave keys out to fall back to executables on `PATH`.

`cover_images_dir` is searched (after the project folder) when resolving `background_image` paths. `ttf_fonts_dir` is searched (after the project folder) when resolving `overlay_text.font` paths. `project_root_dir` is used to resolve JSON config paths passed to `render` or `batch` when they are relative and not found in the current directory.
