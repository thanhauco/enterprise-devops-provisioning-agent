from pathlib import Path

import pytest

from devops_agent.config import load_config

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def config():
    return load_config(str(ROOT / "config" / "project.example.yaml"))
