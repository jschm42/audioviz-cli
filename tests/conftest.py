# Configuration file for pytest

import sys
from pathlib import Path

import pytest

# Add the clipweaver package to the Python path
sys.path.insert(0, str(Path(__file__).parent))


@pytest.fixture(autouse=True)
def env_file(tmp_path, monkeypatch):
    """Keeps the .env of whoever runs the tests out of them."""
    path = tmp_path / "env" / ".env"
    path.parent.mkdir()
    monkeypatch.setattr("clipweaver.app_config.ENV_FILE", path)
    for name in ("CLIPWEAVER_PORT", "CLIPWEAVER_DATA_DIR"):
        monkeypatch.delenv(name, raising=False)
    return path
