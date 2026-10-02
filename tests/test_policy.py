from pathlib import Path
from devops_agent.config import load_config
from devops_agent.policy import validate_policy


def test_example_config_requires_org_and_azure_values():
    cfg = load_config(str(Path("config/project.example.yaml")))
    errors = validate_policy(cfg)
    assert any("GitHub owner" in e for e in errors)
    assert any("Azure tenant_id" in e for e in errors)
    assert any("Deployment target is manual" in e for e in errors)
