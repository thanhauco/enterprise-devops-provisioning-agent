from pathlib import Path
import yaml
from .models import ProvisioningConfig


def load_config(path: str) -> ProvisioningConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return ProvisioningConfig.model_validate(raw)
