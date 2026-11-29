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


class FullFakeGitHub(FakeGitHub):
    def __init__(self):
        super().__init__()
        self.events = []

    def set_default_branch(self, owner, repo, branch):
        self.events.append(("branch", branch))
        return {}

    def create_ruleset(self, owner, repo, ruleset):
        self.events.append(("ruleset", ruleset["name"]))
        return {}

    def create_environment(self, owner, repo, name, reviewers, deployment_branches,
                           prevent_self_review=False):
        self.events.append(("environment", name, reviewers, deployment_branches, prevent_self_review))
        return {}

    def commit_scaffold(self, owner, repo, branch, files, executable_paths=None):
        self.events.append(("scaffold", len(files), executable_paths))
        return {}


def test_apply_provisions_github_governance_after_signed_approval(config, tmp_path, monkeypatch):
    from devops_agent.approvals import issue_approval
    config.github.owner = "example-org"
    config.project.cost_center = "CC-100"
    config.github.environments[2].required_reviewers = ["team:platform-approvers"]
    config.github.environments[2].prevent_self_review = True
    config.github.environments[3].required_reviewers = ["team:prod-approvers"]
    config.github.environments[3].prevent_self_review = True
    config.azure.tenant_id = "tenant-id"
    config.azure.subscription_id = "subscription-id"
    config.deployment.target = "container-apps"
    config.deployment.container_registry = "sample.azurecr.io"
    config.deployment.container_app_name = "sample-api"
    for env in config.azure.environments.values():
        env.azure_client_id = "client-id"
        env.azure_app_object_id = "app-object-id"
        env.principal_object_id = "principal-object-id"
        env.terraform_client_id = "terraform-client-id"
        env.terraform_app_object_id = "terraform-app-object-id"
        env.terraform_principal_object_id = "terraform-principal-object-id"
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    monkeypatch.setenv("APPROVAL_HMAC_SECRET", "z" * 48)
    monkeypatch.setenv("APPROVAL_USED_TOKENS_PATH", str(tmp_path / "used_approvals.jsonl"))
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    plan = build_plan(config)
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    token = issue_approval(f"provision:{config.github.owner}/{config.github.repository}:{plan['plan_id']}")
    client = FullFakeGitHub()
    result = apply_plan(config, str(plan_path), client=client, approval_token=token)
    assert result["status"] == "github_provisioned"
    assert "github.ruleset" in result["created_or_updated"]
    assert any(event[0] == "scaffold" for event in client.events)
