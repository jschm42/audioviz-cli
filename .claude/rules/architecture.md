# Architecture

## Python package `clipweaver/`

- `cli.py` parses the commands. `batch.py` runs them.
- `config.py` reads the JSON config of a video, `app_config.py` the global `config.json`, port and data folder.
- `ffmpeg_builder.py` builds the render command, `runner.py` runs it. `mastering.py` and `make_ass.py` handle sound and subtitles.
- `studio/` is only imported by the `studio` command, because its packages are optional. Nothing outside may import it at the top of a module.

## Studio server `clipweaver/studio/`

- `server.py` has the routes and turns known errors into messages (`ERROR_CODES`). The work happens in the other modules.
- `about.py` names the version and the Python packages for the About dialog.
- `access.py` checks the sessions of a studio that others could reach and has the routes to sign in and to manage users.
- `accounts.py` stores the users and signs the sessions.
- `loopback.py` opens the sockets of such a studio on all local addresses.
- `settings.py` holds `Studio`, everything the routes share.
- `projects.py` defines the project file with Pydantic (`extra="forbid"`) and stores projects as folders.
- `exports.py` finishes videos and Shorts: file names, sound and SRT files.
- `metadata.py` writes copyright, license and the AI note into a finished video.
- `project_profiles.py` stores projects without their song, from which new ones start. `profiles.py` is only for mastering.
- `ai.py`, `models.py`, `providers.py` and `budget.py` write effects with an AI service and limit the costs.
- `publishing.py` lets the same service write title, description and tags for YouTube. `frontend/src/publishing.ts` adds links, lyrics and copyright in the browser, so that the lyrics are only sent if the user wants the AI to read them.
- `listen.py` and `align.py` find lyric times with Whisper.

## Frontend `frontend/src/`

- `app/` is the interface in Vue.
- `renderer.ts`, `background.ts` and `text.ts` draw a frame with Three.js. `worker.ts` runs them in a worker, for the preview and for the export.
- `visualizer.ts` draws frequencies and waveform, `spectrum.ts` calculates the bars from the analysis. `gpu.ts` has the helpers that it shares with the renderer.
- `shorts.ts` turns a Short into frames of the song.
- `layers.ts` decides which texts and images are visible at a time, `overlay.ts` draws them (`text.ts`, `images.ts`), `fonts.ts` lists the included fonts.
- `probe.ts` and `develop.ts` compile, measure and correct effects written by a model.
- `shader-test.ts` is a separate page without Vue for `python -m clipweaver.studio.shader_test`.

## Things that belong together

- A new project field needs: the model in `studio/projects.py` with a default (old projects lack it), the interface in `frontend/src/project.ts`, `toScene` if it is drawn, a control in the panel, and `docs/studio.md`.
- Preview and export must look the same, so nothing may depend on real time, only on the frame number.
- A new dependency belongs in the About dialog: `PACKAGES` in `studio/about.py` for Python, `BUNDLED` in `frontend/src/app/licenses.ts` for everything that ends up in the built frontend.
- A new included font needs its unchanged file and its license text in `frontend/src/fonts/<id>/` and an entry in `fonts.ts`. Projects name it `builtin/<id>`, so never rename or remove one.
- A new version number goes into `pyproject.toml` and `clipweaver/__init__.py`.
- A new command line option for videos needs `config.py`, `examples/config.json` and `docs/configuration.md`. If the studio can show it, `studio/legacy.py` imports it.
