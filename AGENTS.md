# ClipWeaver agent guidelines

Entry point for every coding agent (Claude Code, Copilot, Codex, Cursor and others) and for people who contribute. The core rules are here, details are in `.claude/rules/`. Claude Code loads those files when they match; other agents read the matching file themselves.

ClipWeaver turns a song into a music video. It has two parts that share the Python package:

- the **command line**, which renders with FFmpeg from a JSON file and needs no extra packages except `python-dotenv`,
- the **studio**, a local FastAPI server with a Vue frontend that renders with WebGL in the browser.

## Core rules

1. **Language**: code, comments, commit messages and documentation are in English. The same goes for all texts in the studio, its error messages and what the AI service is asked to write. `docs/konzept-web-app.md` stays German.
2. **Small modules**: aim for less than 400 lines per file. Put new features in their own module or component instead of growing `studio/server.py`, `config.py` or `mastering.py`.
3. **Flat control flow**: return early instead of nesting deeper than two levels. The linter stops functions with a complexity above 10; split them instead of adding `# noqa`.
4. **Lint before you finish**: this must pass without errors, CI runs the same command.
   ```bash
   poetry run python scripts/lint.py --fix
   ```
5. **Test before you finish**: `poetry run pytest` and `npm --prefix frontend test`. Every fixed bug and every new behavior in Python gets a test.
6. **Docs in the same change**: whoever changes commands, settings, file formats or visible behavior also updates `README.md`, `docs/` and, for settings, `.env.example`.
7. **Old data keeps working**: projects (`studio.json`), JSON configs and the folders from before the renaming (`musvidgen`) must still load.

## Rules by topic

| File | Applies to |
|---|---|
| [architecture.md](.claude/rules/architecture.md) | Where things are and how they work together |
| [python.md](.claude/rules/python.md) | `**/*.py` |
| [frontend.md](.claude/rules/frontend.md) | `frontend/**` |
| [testing.md](.claude/rules/testing.md) | Tests in Python and in the browser |
| [security.md](.claude/rules/security.md) | Server, files, keys, Docker |

## Commands

| Task | Command |
|---|---|
| Install | `poetry install --all-extras` and `npm --prefix frontend ci` |
| Start the studio | `npm --prefix frontend run build`, then `poetry run clipweaver studio` |
| Frontend with hot reload | `npm --prefix frontend run dev`, next to a running studio |
| Lint only staged files | `poetry run python scripts/lint.py --staged` |
| Lint before every commit | `git config core.hooksPath .githooks` |
| One test | `poetry run pytest tests/test_studio.py -k upload --no-cov` |

## Git

- Work on a branch and open a pull request into `main`.
- Commit messages follow Conventional Commits: `feat: Add …`, `fix: …`, `docs: …`, `refactor: …`, `build: …`. The body says why, not which files.
- Never commit `.env`, `config.json`, `projects/` or `clipweaver/studio/static/`.
- Use `git --no-pager`, and look at long files in parts.
