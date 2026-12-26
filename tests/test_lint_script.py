from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "lint.py"


def test_file_names_never_pass_through_a_batch_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = importlib.util.spec_from_file_location("lint_script", SCRIPT)
    assert spec and spec.loader
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    (tmp_path / "node_modules").mkdir()
    commands: list[tuple[str, ...]] = []

    def record(*command: str, cwd: Path) -> bool:
        commands.append(command)
        return True

    monkeypatch.setattr(lint, "FRONTEND", tmp_path)
    monkeypatch.setattr(lint.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(lint, "run", record)

    assert lint.lint_frontend(["a&b.ts"], fix=False)
    assert [command[0] for command in commands] == ["/bin/node", "/bin/node"]
    assert commands[0][-1] == "a&b.ts"
