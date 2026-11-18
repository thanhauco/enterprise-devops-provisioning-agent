import importlib.util
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parents[1] / "templates/repository/infra/terraform/scripts/render_github_config.py")
spec = importlib.util.spec_from_file_location("render_github_config", SCRIPT)
assert spec and spec.loader
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)


def _env(monkeypatch):
    values = {
        "ENVIRONMENT": "dev", "STATE_RESOURCE_GROUP": "rg-state",
        "STATE_STORAGE_ACCOUNT": "stateacct123", "STATE_CONTAINER": "tfstate",
        "AZURE_TENANT_ID": "tenant-123", "AZURE_SUBSCRIPTION_ID": "sub-123",
        "TF_AZURE_CLIENT_ID": "client-123", "AZURE_RESOURCE_GROUP": "rg-app-dev",
        "ACR_NAME": "exampleacr123", "SHARED_ACR_RESOURCE_GROUP": "rg-app-dev",
        "CONTAINER_APP_NAME": "ca-app-dev", "KEY_VAULT_NAME": "kv-app-dev",
        "COST_CENTER": 'finance "platform"', "DATA_CLASSIFICATION": "internal",
        "INGRESS_EXTERNAL_ENABLED": "false",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)


def test_renderer_escapes_strings_and_sets_dev_registry(monkeypatch, tmp_path):
    _env(monkeypatch)
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    renderer.main()
    backend = (tmp_path / "generated/backend.hcl").read_text()
    tfvars = (tmp_path / "generated/environment.auto.tfvars").read_text()
    assert 'key                  = "ai-platform/dev.tfstate"' in backend
    assert 'cost_center = "finance \\\"platform\\\""' in tfvars
    assert "create_acr = true" in tfvars


def test_renderer_rejects_shell_or_hcl_injection(monkeypatch, tmp_path):
    _env(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", 'dev\ncreate_acr = true')
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    with pytest.raises(SystemExit, match="invalid format"):
        renderer.main()


def test_non_dev_never_creates_shared_registry(monkeypatch, tmp_path):
    _env(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    renderer.main()
    tfvars = (tmp_path / "generated/environment.auto.tfvars").read_text()
    assert "create_acr = false" in tfvars
