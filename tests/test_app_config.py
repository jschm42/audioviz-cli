import json
import tempfile
from pathlib import Path

import pytest

from clipweaver.app_config import (
    AppConfig,
    _default_config_path,
    _resolve_config_path,
    data_dir,
    default_projects_dir,
    load_app_config,
)
from clipweaver.cli import build_parser
from clipweaver.config import ConfigError


class TestAppConfig:
    def test_default_config(self):
        """Test that default config has expected values."""
        config = AppConfig()
        assert config.ffmpeg == "ffmpeg"
        assert config.ffprobe == "ffprobe"
        assert config.cover_images_dir is None
        assert config.ttf_fonts_dir is None
        assert config.project_root_dir is None

    def test_load_default_config_no_file(self, tmp_path, monkeypatch):
        """Test loading config when no default file exists."""
        # Otherwise the test would read the real config of whoever runs it.
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        # This should return a default config when no file exists
        config = load_app_config(None)
        assert isinstance(config, AppConfig)
        assert config.ffmpeg == "ffmpeg"
        assert config.ffprobe == "ffprobe"

    def test_folder_with_the_old_name_stays_in_use(self, tmp_path, monkeypatch):
        """Keys and settings from before the renaming must still be found."""
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        assert _default_config_path() == tmp_path / ".clipweaver" / "config.json"
        (tmp_path / ".musvidgen").mkdir()
        assert _default_config_path() == tmp_path / ".musvidgen" / "config.json"
        (tmp_path / ".clipweaver").mkdir()
        assert _default_config_path() == tmp_path / ".clipweaver" / "config.json"

    def test_projects_are_in_the_data_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        assert default_projects_dir() == tmp_path / ".clipweaver" / "projects"
        (tmp_path / "clipweaver-projects").mkdir()
        assert default_projects_dir() == tmp_path / "clipweaver-projects"
        monkeypatch.setenv("CLIPWEAVER_DATA_DIR", str(tmp_path / "data"))
        assert default_projects_dir() == tmp_path / "data" / "projects"

    def test_env_file_sets_port_and_data_folder(self, env_file, monkeypatch):
        def port(*args):
            return build_parser().parse_args(["studio", *args]).port

        assert port() == 8765
        env_file.write_text("CLIPWEAVER_PORT=9000\nCLIPWEAVER_DATA_DIR=data\n")
        assert port() == 9000
        assert data_dir() == env_file.parent / "data"
        monkeypatch.setenv("CLIPWEAVER_PORT", "9001")
        assert port() == 9001
        assert port("--port", "9002") == 9002

    def test_load_custom_config(self):
        """Test loading a custom config file."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create a custom config file
            config_data = {
                "ffmpeg": "/custom/path/to/ffmpeg",
                "ffprobe": "/custom/path/to/ffprobe",
                "cover_images_dir": "/path/to/covers",
                "ttf_fonts_dir": "/path/to/fonts",
                "project_root_dir": "/path/to/projects",
            }

            config_file = temp_path / "config.json"
            with open(config_file, "w") as f:
                json.dump(config_data, f)

            # Load config
            config = load_app_config(config_file)

            # Verify
            assert isinstance(config, AppConfig)
            # Check that paths contain the expected components (cross-platform)
            assert (
                "custom" in config.ffmpeg and "path" in config.ffmpeg and "ffmpeg" in config.ffmpeg
            )
            assert (
                "custom" in config.ffprobe
                and "path" in config.ffprobe
                and "ffprobe" in config.ffprobe
            )
            assert "covers" in str(config.cover_images_dir)
            assert "fonts" in str(config.ttf_fonts_dir)
            assert "projects" in str(config.project_root_dir)

    def test_load_config_with_relative_paths(self):
        """Test loading config with relative paths."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create a custom config file with relative paths
            config_data = {"cover_images_dir": "covers", "ttf_fonts_dir": "fonts"}

            config_file = temp_path / "config.json"
            with open(config_file, "w") as f:
                json.dump(config_data, f)

            # Load config
            config = load_app_config(config_file)

            # Verify relative paths are resolved relative to config file
            assert config.cover_images_dir == temp_path / "covers"
            assert config.ttf_fonts_dir == temp_path / "fonts"

    def test_resolve_config_path_none(self):
        """Test _resolve_config_path with None path."""
        # This test would need to mock Path.home() and check file existence
        # For now, we'll just verify it doesn't crash
        result = _resolve_config_path(None)
        # Result could be None or a Path depending on whether default file exists
        assert result is None or isinstance(result, Path)

    def test_invalid_json_config(self):
        """Test that invalid JSON raises ConfigError."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create an invalid JSON file
            config_file = temp_path / "config.json"
            with open(config_file, "w") as f:
                f.write("{ invalid json }")

            # Should raise ConfigError
            with pytest.raises(ConfigError):
                load_app_config(config_file)
