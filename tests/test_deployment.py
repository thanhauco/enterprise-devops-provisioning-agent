import stat

import pytest

from devops_agent.approvals import issue_approval
from devops_agent.deployment import deploy, rollback


class FakeAzure:
    def __init__(self):
        self.calls = []

    def deploy_container_app(self, **kwargs):
        self.calls.append(kwargs)
        return {"ok": True}

    def deploy_azure_ml(self, **kwargs):
        self.calls.append(("azure-ml", kwargs))
        return {"ok": True}


def test_digest_is_promoted_in_order_and_production_is_approved(config, tmp_path, monkeypatch):
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    monkeypatch.setenv("DEPLOYMENT_HISTORY_PATH", str(tmp_path / "history.jsonl"))
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("APPROVAL_USED_TOKENS_PATH", str(tmp_path / "used_approvals.jsonl"))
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


def test_azure_ml_uses_environment_runtime_name_and_restrictive_history_mode(config, tmp_path, monkeypatch):
    history_path = tmp_path / "history.jsonl"
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    monkeypatch.setenv("DEPLOYMENT_HISTORY_PATH", str(history_path))
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    config.deployment.target = "azure-ml"
    config.deployment.container_registry = "example.azurecr.io"
    config.deployment.azure_ml_endpoint = "sample-endpoint"
    config.deployment.azure_ml_deployment = None
    config.azure.environments["dev"].runtime_name = "blue-dev"
    digest = "sha256:" + "c" * 64
    azure = FakeAzure()

    result = deploy(config, "dev", digest, azure=azure)

    assert result["status"] == "deployed"
    assert azure.calls == [(
        "azure-ml",
        {
            "endpoint": "sample-endpoint",
            "deployment": "blue-dev",
            "image": f"example.azurecr.io/{config.deployment.image_name}@{digest}",
            "resource_group": config.azure.environments["dev"].resource_group,
        },
    )]
    assert stat.S_IMODE(history_path.stat().st_mode) == 0o600


def test_rollback_skips_consecutive_identical_digests(config, tmp_path, monkeypatch):
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    monkeypatch.setenv("DEPLOYMENT_HISTORY_PATH", str(tmp_path / "history.jsonl"))
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    config.deployment.target = "container-apps"
    config.deployment.container_registry = "example.azurecr.io"
    config.deployment.container_app_name = "sample-api"
    digest_one = "sha256:" + "1" * 64
    digest_two = "sha256:" + "2" * 64
    azure = FakeAzure()

    deploy(config, "dev", digest_one, azure=azure)
    deploy(config, "dev", digest_two, azure=azure)
    deploy(config, "dev", digest_two, azure=azure)

    rolled_back = rollback(config, "dev", azure=azure)
    assert rolled_back["digest"] == digest_one


def test_rollback_requires_distinct_previous_digest(config, tmp_path, monkeypatch):
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    monkeypatch.setenv("DEPLOYMENT_HISTORY_PATH", str(tmp_path / "history.jsonl"))
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    config.deployment.target = "container-apps"
    config.deployment.container_registry = "example.azurecr.io"
    config.deployment.container_app_name = "sample-api"
    digest = "sha256:" + "3" * 64
    azure = FakeAzure()

    deploy(config, "dev", digest, azure=azure)
    deploy(config, "dev", digest, azure=azure)

    with pytest.raises(ValueError, match="No previous distinct deployment"):
        rollback(config, "dev", azure=azure)
