"""Runs the linters for Python and the frontend: all files, or only the staged ones."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
FRONTEND_FILES = {".ts", ".vue", ".js"}


def run(*command: str, cwd: Path = ROOT) -> bool:
    print("$", *command, flush=True)
    return subprocess.run(command, cwd=cwd, check=False).returncode == 0


def staged_files() -> list[Path]:
    command = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"]  # noqa: S607
    output = subprocess.run(command, cwd=ROOT, capture_output=True, check=True).stdout.decode()
    return [ROOT / name for name in output.split("\0") if name]


def lint_python(targets: list[str], fix: bool) -> bool:
    ruff = [sys.executable, "-m", "ruff"]
    # Linting comes first, because its fixes can need formatting.
    checked = run(*ruff, "check", *(["--fix"] if fix else []), *targets)
    return run(*ruff, "format", *([] if fix else ["--check"]), *targets) and checked


def lint_frontend(targets: list[str], fix: bool) -> bool:
    node = shutil.which("node")
    packages = FRONTEND / "node_modules"
    if node is None or not packages.is_dir():
        print("The frontend packages are missing. Run: npm --prefix frontend ci", file=sys.stderr)
        return False
    fixing = ["--fix"] if fix else []
    # Not through npx: on Windows that is a batch file, and cmd would run parts of a file name
    # such as "a&b.ts" as a command.
    eslint = str(packages / "eslint/bin/eslint.js")
    vue_tsc = str(packages / "vue-tsc/bin/vue-tsc.js")
    linted = run(node, eslint, "--max-warnings", "0", *fixing, *targets, cwd=FRONTEND)
    return run(node, vue_tsc, "--noEmit", cwd=FRONTEND) and linted


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fix", action="store_true", help="Correct what can be corrected")
    parser.add_argument("--staged", action="store_true", help="Only check files staged in Git")
    args = parser.parse_args()

    python, frontend = ["."], ["."]
    if args.staged:
        files = staged_files()
        python = [str(file) for file in files if file.suffix == ".py"]
        frontend = [
            str(file)
            for file in files
            if file.suffix in FRONTEND_FILES and file.is_relative_to(FRONTEND)
        ]
    results = []
    if python:
        results.append(lint_python(python, args.fix))
    if frontend:
        results.append(lint_frontend(frontend, args.fix))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
