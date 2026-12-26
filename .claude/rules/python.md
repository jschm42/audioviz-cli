---
paths:
  - "**/*.py"
---

# Python

- Python 3.11 is the oldest supported version. Start modules with `from __future__ import annotations`.
- Annotate all parameters and return values. Avoid `Any` where the type is known.
- Every module of the studio has a docstring that says what it is for. Comment why something is done, not what the next line does.
- Use dataclasses for the command line config and Pydantic models with `extra="forbid"` for everything that comes in over HTTP or from project files.
- Raise the error class of the area (`ConfigError`, `ProjectError`, `AiError` and so on) with a message that tells the user what to do. Never swallow an exception silently.
- Call programs with a list of arguments, never through a shell. Pass `check=` explicitly.
- Read and write text with `encoding="utf-8"`, and JSON files through `write_json`, which cannot leave half a file.
- `ruff` formats and checks. Settings with their reasons are in `pyproject.toml`.
