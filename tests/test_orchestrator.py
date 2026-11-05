import json
import pytest
from devops_agent.orchestrator import apply_plan
from devops_agent.planner import build_plan


class FakeGitHub:
    def __init__(self):
        self.created = []
        self.closed = False

    def create_repository(self, owner, name, description, visibility):
        self.created.append((owner, name, description, visibility))
        return {"html_url": f"https://github.com/{owner}/{name}"}

    def close(self):
        self.closed = True


def test_apply_requires_mutation_flag(config, tmp_path, monkeypatch):
    monkeypatch.delenv("PROVISIONING_ALLOW_MUTATIONS", raising=False)
    with pytest.raises(PermissionError):
        apply_plan(config, str(tmp_path / "plan.json"))


def test_apply_rejects_stale_plan(config, tmp_path, monkeypatch):
    config.github.owner = "example-org"
    config.azure.tenant_id = "tenant-id"
    config.azure.subscription_id = "subscription-id"
    config.deployment.target = "container-apps"
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    path = tmp_path / "plan.json"
    plan = build_plan(config)
    plan["plan_id"] = "stale"
    path.write_text(json.dumps(plan), encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprint"):
        apply_plan(config, str(path), client=FakeGitHub())
