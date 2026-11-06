from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import ValidationError

load_dotenv(override=False)

from .models import ProvisioningConfig


def load_config(path: str) -> ProvisioningConfig:
    """Load YAML configuration using safe parsing and validate its schema."""
    config_path = Path(path).expanduser().resolve()
    if not config_path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Configuration root must be a YAML mapping")
    try:
        return ProvisioningConfig.model_validate(raw)
    except ValidationError as exc:
        raise ValueError(f"Invalid provisioning configuration: {exc}") from exc
