---
paths:
  - "tests/**"
  - "frontend/src/**/*.test.ts"
---

# Testing

- Python tests are in `tests/`, one file per area. Name a test after the behavior: `test_rejects_foreign_host_and_origin`.
- Tests never read the config, `.env` or projects of whoever runs them. `tests/conftest.py` redirects the `.env`; use `tmp_path` for everything else.
- Tests never call an AI service or download a model. Use the fakes in `tests/test_studio_ai.py` and the local server in `tests/test_studio_providers.py`.
- Tests that need FFmpeg are marked with `needs_ffmpeg`.
- Frontend tests run with `node --test` and cover modules without Vue or WebGL.
- Changes to the interface or the renderer are also checked in a browser: open a project, change a value, reload, and export a short song.
