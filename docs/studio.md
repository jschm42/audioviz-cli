# The studio in detail

Start it with `poetry run clipweaver studio`. `--port` or `CLIPWEAVER_PORT` in `.env` changes the port
(default: 8765) and `--no-browser` only starts the server.

The studio only answers requests from your own computer.

The **data folder** holds settings, API keys and projects. It is `~/.clipweaver`, unless you set
`CLIPWEAVER_DATA_DIR` in the `.env` of the checkout (see `.env.example`) or in the environment, which
wins. Projects in an existing `~/clipweaver-projects` stay there as long as nothing is set.

- **FFmpeg**: if the studio does not find it, a dialog shows how to install it and asks for its path.
  **Later** closes the dialog until the page is loaded again. The paths are also in the settings.
- **Projects** are folders with a `studio.json` and copies of all files they need. They are in
  `project_root_dir`, else in `projects` in the data folder; `--projects DIR` chooses another folder.
  Changes are saved automatically. **Duplicate**, on the projects page and in the editor, makes a copy
  with its own files. Deleted projects and effects are moved to `.trash` in that folder.
- **Project profiles**: **Save as profile** in the editor keeps the settings of a project with its
  background, images and fonts, but without the song, the text and offset of the lyrics, the file
  name of the export, the Shorts and the texts under **Metadata** that belong to the song. Choose the profile next to the title when you create a project. The new project
  gets its own copies, so later changes to the profile do not affect it. Saving under an existing name
  replaces that profile. Profiles are stored in `.profiles` next to the projects.
- **Import**: the projects page turns a JSON config of the command line into a project and lists
  what could not be taken over. The config itself is not changed.
- **Lyrics** can be typed in, loaded (`.lrc`, `.txt`, `.srt`, `.ass`, aeneas `.json`) or timed by
  pressing a button while the song plays. Lines are stored with their start time only: each
  is shown until the next one starts, for at most 8 seconds.
- **Automatic lyrics timing**: speech recognition (Whisper) listens to the song and puts a time in
  front of every line of your text. It runs on your computer; only the chosen model is downloaded
  once. Expect a minute or two per song with the model `small`. Lines that could not be heard
  are listed, so that you can check them. Tags in square brackets such as `[Chorus]` are ignored: on
  a line of their own they stay without a time, inside a line of lyrics they are removed.
- **Background**: any number of pictures and videos that play one after the other and start over
  until the song ends, with an adjustable cross-fade. Videos are shown in full length or for a
  chosen time; their sound is not used. The browser has to know the codec, MP4 with H.264 is safe.
- **Visualizer**: shows the frequencies (bars, mirrored bars, dots, spectrum line or area) or the
  waveform (wave line or area), straight or as a ring. The presets are a quick start and keep your
  colors and opacity.
  - *Colors*: two or three colors that change along the picture, with the height or with the loudness,
    and a glow.
  - *Size and position*: width or radius, height, center and rotation.
  - *Frequencies*: number of bars, the range in Hz, where the low frequencies are, and the contrast
    between loud and quiet ones.
  - *Bars*: round corners, and blocks like on an LED meter.
  - *Movement*: how slowly bars fall, how long peak markers stay, growing with the bass, and how fast
    a ring turns.
- **Images**: up to 50 pictures (`.png`, `.jpg`, `.webp`) in front of the effect and visualizer and
  behind lyrics and texts, for example a logo or a cover. Each has its own position, size, opacity,
  rotation, round corners and shadow. They are visible at the same time or one after the other, like texts.
- **Texts**: up to 50 texts, each with its own font, colors and position. They are visible all at the
  same time for the whole song, or one after the other, each for its own number of seconds. A sequence
  starts over until the song ends, unless you switch that off. An empty text makes a pause. The
  optional fade applies to every text of a sequence, else to the start and end of the song.
- **Shadow** of texts, lyrics and images: off at an opacity of 0%. A dark shadow is hardly visible on
  a dark background; a light color or an outline helps there.
- **Look of texts and lyrics**: both have the same settings. **Opacity** applies to the whole text with
  its shadow, glow, outline and box. A **gradient** runs from the color to a second color, from top to
  bottom or from left to right, across all rows. **Glow** puts a light behind the letters. With an
  **animation** the text rises, zooms in or is written word by word or letter by letter. It plays at the
  start of every line of the lyrics and of every text of a sequence; texts that are visible all at the
  same time play it once at the start of the song. If a text is shown only briefly, its animation is
  complete after half of that time.
- **Sliders**: every value with a slider can also be typed in as a number next to its name.
- **Fonts**: 12 fonts from Google Fonts are included, with a hint which music they suit. You can also
  use your own files (`.ttf`, `.otf`, `.woff2`), for texts and lyrics.
- **Mastering profiles**: seven come with the studio. Change the values and save them as your own
  profile, which is then available in every project (stored in `.mastering` next to the projects).
- **Export** writes H.264 MP4 files to `exports/` in the project. Keep the tab in the
  foreground meanwhile. The sound always has 48 kHz, as YouTube recommends. The sample rate under
  **Mastering** only applies to the WAV and MP3 files.
- **Shorts**: in the section **Export**, choose up to 20 parts of the song, each with a start and a
  length of at most 180 seconds. Each becomes a portrait video of 1080 × 1920 pixels, named
  `<file name>-short-1.mp4` and so on. The picture is drawn anew for this format, not cropped.
  Positions are relative, so check with **Preview in portrait** whether texts and images still fit.
  The sound of a Short is faded in and out briefly.
- **Copyright and AI**: a copyright line, a license and a note whether AI created the video or helped
  with it. All three are saved inside every exported video and Short: as MP4 tags (copyright and
  comment) and as XMP. There, the AI note is the machine-readable *Digital Source Type* of the
  [IPTC](https://cv.iptc.org/newscodes/digitalsourcetype/). Videos that were exported before, the
  mastered WAV and MP3 files and the SRT files do not get them. The note helps with the transparency
  rules of the EU AI Act (Article 50), but does not guarantee that you meet them. It is not visible in
  the picture, is not signed (no C2PA) and can get lost when a platform processes the video. So also
  use the platform's own setting for AI content.
- **SRT files**: with **Save lyrics as SRT file**, every exported video gets an `.srt` file of the same
  name, for example to upload as subtitles on YouTube. The times in the file of a Short match the
  Short. This also works if the lyrics are not shown in the picture. Lyrics without times get the same
  estimated times as in the video.
- **Metadata**: title, description, hashtags and tags for YouTube, to copy when you upload the video.
  Nothing is uploaded by the studio. Type them yourself, or describe the song and let the AI write
  them, see [Texts by AI](#texts-by-ai). The finished description is put together from your text, your
  links, the lyrics if you want (without times and tags in square brackets), copyright, license and AI
  note, and the hashtags. The section shows how much of YouTube's limits is used: 100 characters for
  the title, 5,000 for the description and 500 for all tags. Artist, style, language, links and
  the choice to use the lyrics are also saved in project profiles.

The version is at the bottom of every page. **About** next to it lists the software and fonts that
ClipWeaver uses, with licenses.

The studio renders with its own WebGL renderer, so an imported config looks similar but not
identical to the FFmpeg video.

## Docker

`scripts/docker.sh` (Linux, macOS) and `scripts/docker.ps1` (Windows) take a command:

- `create` builds the image from your checkout and starts the container. Run it again after changing
  `.env` or the code. It is also what the scripts do without a command.
- `update` runs `git pull`, fetches newer base images, then does the same.

`docker compose logs -f` shows the output and `docker compose --profile https down` removes the
containers. Your data stays, because the data folder is mounted from your computer. Good to know:

- You **sign in** with a name and a password, see [Users](#users). At the first start, the scripts
  print a setup code for the first account.
- The address is `http://clipweaver.localhost:8765`, so that the sign-in is not sent to other programs
  on `127.0.0.1`. Chrome, Edge and Firefox know such names. If your browser does not find it, add the
  line `127.0.0.1 clipweaver.localhost` to the `hosts` file of your computer.
- Sign-in and address apply whenever `--host` is not `127.0.0.1`. The studio then uses the port on
  `127.0.0.1` and `::1` and does not start if another program has one of them.
- The container always uses `projects` in the data folder, not projects stored elsewhere.
- It has its own settings in `config.docker.json`, because paths differ from those on your computer.
  API keys are shared.
- Speech recognition models are stored in `models` in the data folder.
- Claude needs a stored key, the sign-in on your computer is not available.
- A server on your computer, such as Ollama, has the address `http://host.docker.internal:11434/v1`.
  It has to accept connections from the container.

### Users

A studio that others could reach, in Docker or with `--host` or `--public-url`, asks for a name and a
password. A studio that only listens on `127.0.0.1` needs no sign-in.

- **First account**: open the studio and enter the setup code. It is printed at the start and is in
  `studio-setup-code` in the data folder until the account exists. The same applies once after
  updating from a version with an access token in the address; old addresses open the sign-in.
- **More users**: add them on the **Admin** page, where you also change passwords and delete users.
  All users have the same rights and see the same projects.
- **Sessions** last 30 days. A new password ends the sessions of that user in all other browsers.
- After five wrong tries, signing in with that name is blocked for a minute.
- **Forgotten password**: another user can set a new one. If nobody can sign in any more, delete
  `users.json` in the data folder and run `docker compose restart`, or restart the studio. This removes
  all users, but no projects, and gives you a new setup code.

### From another computer

Without further settings, only the computer that runs Docker can open the studio. For access from
your network, write the address of that computer into `.env` and run `create` again:

```ini
CLIPWEAVER_HTTPS_HOST=192.168.1.5
CLIPWEAVER_HTTPS_PORT=8443
```

This starts nginx as a second container that offers the studio over HTTPS. The script then also prints
the address for other computers. It has to be exactly this address: the studio refuses other names. Remove the setting and run `create` again to switch it off.

- **Certificate**: the browser warns once, because the certificate is made on your computer and no
  authority has signed it. Continue to the page, or import `https/<address>.crt` from the data folder
  as trusted on the other computer. To use your own certificate, replace the `.crt` and `.key` files
  there and run `create` again; it is never overwritten.
- **Only for your own network**: whoever can sign in can change settings and start programs in the
  container. Do not forward the port to the internet.
- **Other programs on the same address**: browsers send the session of the studio to every HTTPS port
  of a host. If you do not trust another web server there, give the studio a name of its own.
- Docker opens the port past firewalls such as `ufw`.

A **reverse proxy of your own** works too, in front of a studio without Docker: start it with
`--public-url https://studio.example.com` or set `CLIPWEAVER_PUBLIC_URL`. The proxy has to pass on the
`Host` header unchanged and must not limit the size of uploads.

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
`.env.example`. It is not the `.env` of the checkout, which sets port and data folder. It wins over variables of the environment. A studio
that others could reach requires signing in, see [Users](#users).

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Most services charge for this. A monthly limit applies, 10 dollars unless you change it in the settings. Your description, the
shader and, if you want the model to check the result, three pictures of it are sent. The pictures
show a drawn test image unless you choose your own background. The song is never sent.

## Texts by AI

In the section **Metadata**, the same service writes title, description, hashtags and tags for YouTube in
the language you choose. Each time is one call and counts toward the monthly limit. Only the
project title, the artist, the language and what you provide about the song are sent. You need at least one of:

- **Style of the music**: genre, mood, instruments and voice, or the style prompt of a music generator.
- **Use the lyrics**: the AI reads the text from the section **Lyrics**, without times and tags, to find
  theme and mood. This is off by default, because the lyrics are then sent to the AI service.
- **Notes about the song**: for example the story behind it and who was involved.

The song itself is never sent. To show the lyrics in the description, switch on **Add the lyrics**; the
studio does that itself, without the AI. Check the texts before you publish them.

## AI effect test

Lets Claude write effects for 20 styles and measures how many work, how many corrections they
need and what they cost. This makes paid Claude API calls.

```bash
poetry run python -m clipweaver.studio.shader_test /path/to/song.wav --max-cost 6
```

Results go to `shader-test/` (report, pictures, effects). An interrupted test continues there
on the next start. To use the effects, load the files from `shader-test/effects` on the **Effekte** page.

## Frontend development

The studio is written in Vue 3 and Tailwind CSS. Run `npm run dev` in `frontend/` next to the studio
server, `npm run check` for the types, `npm run lint` for the linter and `npm test` for the tests.
