<div align="center">

<img src="frontend/public/logo.svg" alt="ClipWeaver logo" width="100" height="100" />

# ClipWeaver

**Turn a song into a music video.**

An open-source, local-first music video maker: a browser studio with audio-reactive effects, AI-written shaders and automatic lyric timing, plus an FFmpeg command line for batches.

[![License: MIT](https://img.shields.io/badge/license-MIT-0ea5e9.svg)](LICENSE)
[![Tests](https://github.com/jschm42/clipweaver/actions/workflows/test.yml/badge.svg)](https://github.com/jschm42/clipweaver/actions)
![Python 3.11+](https://img.shields.io/badge/python-3.11+-3776ab?logo=python&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?logo=ffmpeg&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-studio-42b883?logo=vuedotjs&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06b6d4?logo=tailwindcss&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-WebGL-000000?logo=threedotjs&logoColor=white)

[Try it](#-try-it) · [Features](#-key-features) · [How it works](#-how-it-works) · [Quick Start](#-quick-start) · [Command Line](#%EF%B8%8F-command-line) · [AI Services](#-supported-ai-services) · [Development](#%EF%B8%8F-development)

</div>

<br />

## ⚡ Try it

You need Python 3.11+, [Poetry](https://python-poetry.org/docs/#installation) 2, Node.js 20.19+ or 22.12+, and `ffmpeg` with `ffprobe` on the `PATH`.

```bash
git clone https://github.com/jschm42/clipweaver.git
cd clipweaver
poetry install --all-extras
npm --prefix frontend ci
npm --prefix frontend run build
poetry run clipweaver studio
```

The studio opens at `http://127.0.0.1:8765`. If it does not find FFmpeg, a dialog helps you to set it up. Create a project, add a song, pick an effect and export the video. An AI service is optional: 13 effects are built in. The studio is experimental, and it was tested in Chrome.

<table>
  <tr>
    <td width="33%"><a href="docs/screenshots/editor.jpg"><img src="docs/screenshots/small/editor.jpg" alt="Editor" /></a></td>
    <td width="33%"><a href="docs/screenshots/effects.jpg"><img src="docs/screenshots/small/effects.jpg" alt="Effects" /></a></td>
    <td width="33%"><a href="docs/screenshots/lyrics.jpg"><img src="docs/screenshots/small/lyrics.jpg" alt="Lyrics" /></a></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Editor</b>: live preview, visualizer and a timeline that shows beats and lyric lines</sub></td>
    <td align="center"><sub><b>Effects</b>: WebGL shaders that react to bass, mids, treble and beats</sub></td>
    <td align="center"><sub><b>Lyrics</b>: timed by local speech recognition, by hand or from a file</sub></td>
  </tr>
  <tr>
    <td width="33%"><a href="docs/screenshots/mastering.jpg"><img src="docs/screenshots/small/mastering.jpg" alt="Mastering" /></a></td>
    <td width="33%"><a href="docs/screenshots/export.jpg"><img src="docs/screenshots/small/export.jpg" alt="Export" /></a></td>
    <td width="33%"><a href="docs/screenshots/projects.jpg"><img src="docs/screenshots/small/projects.jpg" alt="Projects" /></a></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Mastering</b>: seven profiles, from streaming to lo-fi, that you can extend</sub></td>
    <td align="center"><sub><b>Export</b>: H.264 MP4 in landscape, portrait or your own size, up to 4K</sub></td>
    <td align="center"><sub><b>Projects</b>: one folder per video, with everything it needs</sub></td>
  </tr>
</table>

---

## ✨ Key Features

<table>
<tr>
<td width="50%" valign="top">

### 🎬 Browser Studio
- **Live preview:** Every change is visible at once and saved automatically.
- **Audio-reactive effects:** Shaders follow level, bass, mids, treble, onsets and beats.
- **Effects by AI:** Describe a look, get up to four variants. Each one is compiled and measured with your song, and errors go back to the model for correction.
- **Background loops:** Any number of pictures and videos with adjustable cross-fades.
- **Visualizer:** Bars, dots, lines or areas, straight or as a ring, with up to three colors, glow, peak markers and eight presets.
- **Images:** Logos, covers or photos in front of the effect, at the same time or one after the other.
- **Texts:** Any number at the same time or one after the other, with optional fades. 12 fonts for different kinds of music are included, and you can add your own.
- **Text looks:** Opacity, gradients, glow and animations, for lyrics and all other texts.
- **Lyric timing:** Whisper listens to the song on your computer and puts a time in front of every line.
- **Project profiles:** Save the look of a video and start new projects with it.
- **Export in the browser:** H.264 MP4 at 24 to 60 fps, up to 3840 pixels wide or high.
- **Shorts and subtitles:** Turns the best parts of a song into portrait videos and saves the lyrics as SRT files.
- **Copyright and AI note:** Saves copyright, license and a machine-readable "Created by AI" note in the video.
- **Metadata for YouTube:** Title, description, hashtags and tags to copy, typed by you or written by AI from your lyrics, the style of the music and notes.

</td>
<td width="50%" valign="top">

### ⌨️ Command Line and Audio
- **One JSON file per video:** Background, audio, lyrics, title, spectrum and output.
- **Batch rendering:** A folder of configs, or one template for a folder of WAV files.
- **Mastering:** Compressor, expander, EQ, limiter and two-pass loudness normalization.
- **Loudness check:** Measures LUFS, true peak and loudness range against your targets.
- **Lyrics to subtitles:** Turns text, LRC-style times or an aeneas map into an ASS file.
- **From JSON to studio:** Imports a command line config as a studio project.
- **Local-first:** Projects are plain folders. The song never leaves your computer.

</td>
</tr>
</table>

---

## 🎯 How It Works

1. **Listen:** The server decodes the song and measures level, frequency bands and beats for every frame.
2. **Draw:** The browser renders background, effect, visualizer, images, texts and lyrics with WebGL. Preview and export use the same renderer.
3. **Export:** The browser encodes the pictures, and FFmpeg adds the original or mastered sound.

The command line works without a browser and draws with FFmpeg filters only. An imported config therefore looks similar in the studio, but not identical.

More about projects, lyrics, backgrounds and effects: [The studio in detail](docs/studio.md).

---

## 🚀 Quick Start

### Studio

Install and start it as shown in [Try it](#-try-it). Settings, API keys and projects are stored in `~/.clipweaver`. To change the folder or the port, copy `.env.example` to `.env` and edit it:

```ini
CLIPWEAVER_PORT=8765
CLIPWEAVER_DATA_DIR=/path/to/data
```

### Studio with Docker

This needs only Docker with Compose, and uses the same `.env`:

```bash
sh scripts/docker.sh create    # Windows: powershell -ExecutionPolicy Bypass -File scripts/docker.ps1 create
sh scripts/docker.sh update    # pulls the latest version and rebuilds the container
```

Open the address that the script prints. At the first start it also prints a setup code, with which you create your account; after that you sign in with name and password. You can add more users on the Admin page, see [Users](docs/studio.md#users). To use the studio from another computer in your network, see [HTTPS](docs/studio.md#from-another-computer). Details: [Docker](docs/studio.md#docker).

### Command line only

This needs neither Node.js nor the extra packages:

```bash
poetry install
poetry run clipweaver render my-video.json
```

A minimal `my-video.json`, with the files next to it:

```json
{
  "background_image": "background.jpg",
  "audio": "song.mp3",
  "overlay_text": { "text": "My Song Title" }
}
```

This writes `my-video.mp4`. A longer example is in [`examples/config.json`](examples/config.json); all options are in the [configuration reference](docs/configuration.md).

---

## ⌨️ Command Line

Put `poetry run` in front of the commands, or activate the environment first (`poetry env activate` prints the command for your shell).

| Command | What it does |
|---|---|
| `clipweaver render config.json` | Renders one video |
| `clipweaver batch configs/` | Renders every `*.json` in a folder |
| `clipweaver batch --config template.json wavs/` | Renders one video per WAV file with a shared config |
| `clipweaver master song.wav` | Writes `song_mastered.wav` and `song_mastered.mp3` |
| `clipweaver master-batch wavs/` | Masters every WAV file in a folder |
| `clipweaver lyrics song.mp3 lyrics.txt lyrics.ass` | Creates an ASS subtitle file |
| `clipweaver studio` | Starts the browser studio |

ClipWeaver used to be called `musvidgen`. The old command still works, and existing `~/.musvidgen`, `~/musvidgen-projects` and `~/clipweaver-projects` folders stay in use, unless you set `CLIPWEAVER_DATA_DIR`.

- **Batch template:** `audio` can be left out. The video is named after the WAV file, and `{filename}` in `overlay_text.text` is replaced with that name.
- **Mastering config:** `master` and `master-batch` accept `--config`, either a project file with a `mastering` block or a file with just that block.
- **Checks:** `--validate` measures the loudness after mastering. `clipweaver --print-command render …` shows the FFmpeg commands.
- **Lyrics:** The text file can contain section headers such as `[Chorus]` and times such as `[00:12.40] First line`. `--map map.json` uses timings from aeneas.

---

## 🔌 Supported AI Services

An online service is only used for writing effects and the texts for YouTube. Set it up on the **Admin** page of the studio.

| Service | Models | Notes |
|---|---|---|
| **Claude** (Anthropic) | `claude-opus-5-6` by default | Uses a stored key, or your sign-in |
| **OpenRouter** | Any model with structured outputs | Costs are what OpenRouter reports |
| **OpenAI-compatible endpoint** | OpenAI, Ollama, LM Studio and others | Costs are calculated from the prices you enter |
| **Whisper** (speech recognition) | `small` recommended | Runs on your computer, no key needed |

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

- **Privacy:** Your description and the shader are sent, and three still pictures if you let the model check its result. For YouTube texts, the project title, artist, language, style and your notes are sent, and the lyrics only if you switch that on. Keys are stored unencrypted in `~/.clipweaver/.env` and never sent to the browser.
- **Costs:** Most services charge for this. A monthly limit applies, 10 dollars unless you change it.

---

## 🛠️ Development

```bash
poetry install --all-extras
poetry run pytest              # Python tests
poetry run python scripts/lint.py --fix  # linters for Python and the frontend
git config core.hooksPath .githooks      # runs them before every commit
npm --prefix frontend test     # frontend tests
npm --prefix frontend run dev  # frontend with hot reload, next to a running studio
```

- [The studio in detail](docs/studio.md)
- [Configuration reference](docs/configuration.md)
- [Rules for coding agents and contributors](AGENTS.md)
- [Design notes](docs/konzept-web-app.md) (German)

---

## 📜 License

ClipWeaver is available under the [MIT License](LICENSE). The included fonts have their own licenses (SIL Open Font License or Apache License), see [frontend/src/fonts](frontend/src/fonts).
