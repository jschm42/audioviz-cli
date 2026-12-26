# The studio in detail

Start it with `poetry run clipweaver studio`. The interface is in German. `--port` changes the port
(default: 8765) and `--no-browser` only starts the server.

The studio only answers requests from your own computer.

- **Projects** are folders with a `studio.json` and copies of all files they need. They are in
  `project_root_dir`, else in `~/clipweaver-projects`; `--projects DIR` chooses another folder.
  Changes are saved automatically. Deleted projects and effects are moved to `.trash` in that folder.
- **Import**: the projects page turns a JSON config of the command line into a project and lists
  what could not be taken over. The config itself is not changed.
- **Lyrics** can be typed in, loaded (`.lrc`, `.txt`, `.srt`, `.ass`, aeneas `.json`) or timed by
  pressing a button while the song plays. Lines are stored with their start time only: each
  is shown until the next one starts, for at most 8 seconds.
- **Automatic lyrics timing**: speech recognition (Whisper) listens to the song and puts a time in
  front of every line of your text. It runs on your computer; only the chosen model is downloaded
  once. Expect a minute or two per song with the model `small`. Lines that could not be heard
  are listed, so that you can check them.
- **Background**: any number of pictures and videos that play one after the other and start over
  until the song ends, with an adjustable cross-fade. Videos are shown in full length or for a
  chosen time; their sound is not used. The browser has to know the codec, MP4 with H.264 is safe.
- **Mastering profiles**: seven come with the studio. Change the values and save them as your own
  profile, which is then available in every project (stored in `.mastering` next to the projects).
- **Export** writes H.264 MP4 files to `exports/` in the project. Keep the tab in the
  foreground meanwhile.

The studio renders with its own WebGL renderer, so an imported config looks similar but not
identical to the FFmpeg video.

## Effects by AI

Describe a look, choose one to four variants, and the model writes the shaders. Each one is compiled
and measured with your song; errors go back to it for up to two corrections. Working effects
are saved to your library and can be used in every project.

The **Admin** page chooses the service and stores API keys:

- **Claude** (Anthropic), the default. Uses a stored key, else your sign-in, see below.
- **OpenRouter** with any model that supports structured outputs. Costs are what OpenRouter reports.
- **OpenAI-compatible endpoints**, for example OpenAI, Ollama or LM Studio. Costs are calculated
  from the token prices you enter; a price of 0 means free.

Keys are saved unencrypted in `.env` next to the global config (`~/.clipweaver/.env`), never in
`config.json`, and never sent to the browser. You can also write that file yourself, see
`.env.example`. It wins over variables of the environment. The page has no login, because the
studio only answers your own computer.

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Most services charge for this. A monthly limit applies, 10 dollars unless you change it in the settings. Your description, the
shader and, if you want the model to check the result, three pictures of it are sent. The pictures
show a drawn test image unless you choose your own background. The song is never sent.

## AI effect test

Lets Claude write effects for 20 styles and measures how many work, how many corrections they
need and what they cost. This makes paid Claude API calls.

```bash
poetry run python -m clipweaver.studio.shader_test /path/to/song.wav --max-cost 6
```

Results go to `shader-test/` (report, pictures, effects). An interrupted test continues there
on the next start. To use the effects, load the files from `shader-test/effects` on the **Effekte** page.

## Frontend development

Run `npm run dev` in `frontend/` next to the studio server, `npm run check` for the types and
`npm test` for the tests.
