from pathlib import Path

import pytest

from devops_agent.config import load_config


def test_missing_config_file_is_clear_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_config(str(tmp_path / "missing.yaml"))


def test_non_mapping_yaml_is_rejected(tmp_path: Path):
    path = tmp_path / "bad.yaml"
    path.write_text("- one\n- two\n", encoding="utf-8")
    with pytest.raises(ValueError, match="YAML mapping"):
        load_config(str(path))
