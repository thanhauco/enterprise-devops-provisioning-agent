import pytest
from devops_agent.deployment import deploy
from devops_agent.approvals import issue_approval


class FakeAzure:
    def __init__(self):
        self.calls = []

    def deploy_container_app(self, **kwargs):
        self.calls.append(kwargs)
        return {"ok": True}


def test_digest_is_promoted_in_order_and_production_is_approved(config, tmp_path, monkeypatch):
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    monkeypatch.setenv("DEPLOYMENT_HISTORY_PATH", str(tmp_path / "history.jsonl"))
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("APPROVAL_HMAC_SECRET", "a" * 48)
    config.deployment.target = "container-apps"
    config.deployment.container_registry = "example.azurecr.io"
    config.deployment.container_app_name = "sample-api"
    config.github.environments[2].required_reviewers = ["team:staging-approvers"]
    config.github.environments[3].required_reviewers = ["team:production-approvers"]
    digest = "sha256:" + "a" * 64
    azure = FakeAzure()
    assert deploy(config, "dev", digest, azure=azure)["status"] == "deployed"
    assert deploy(config, "qa", digest, azure=azure)["status"] == "deployed"
    staging_token = issue_approval(f"deploy:{config.project.name}:staging:{digest}")
    assert deploy(config, "staging", digest, approval_token=staging_token,
                  azure=azure)["status"] == "deployed"
    token = issue_approval(f"deploy:{config.project.name}:production:{digest}")
    assert deploy(config, "production", digest, approval_token=token, azure=azure)["status"] == "deployed"
    assert len(azure.calls) == 4


def test_cannot_skip_promotion_or_use_tag(config, tmp_path, monkeypatch):
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    monkeypatch.setenv("DEPLOYMENT_HISTORY_PATH", str(tmp_path / "history.jsonl"))
    config.deployment.target = "container-apps"
    config.deployment.container_registry = "example.azurecr.io"
    config.deployment.container_app_name = "sample-api"
    config.github.environments[2].required_reviewers = ["team:staging-approvers"]
    config.github.environments[3].required_reviewers = ["team:production-approvers"]
    with pytest.raises(ValueError, match="immutable sha256"):
        deploy(config, "dev", "latest", azure=FakeAzure())
    with pytest.raises(PermissionError, match="Production deployment requires configured reviewers and an approval token"):
        deploy(config, "production", "sha256:" + "b" * 64, azure=FakeAzure())
