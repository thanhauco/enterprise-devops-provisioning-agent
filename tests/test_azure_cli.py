import pytest

from devops_agent.adapters.azure_cli import AzureCLI


def test_existing_resource_group_tags_are_reconciled(monkeypatch):
    cli = AzureCLI()
    calls = []
    def fake_run(args, **kwargs):
        calls.append(args)
        if args[:2] == ["group", "exists"]:
            return "true"
        if args[:2] == ["group", "show"]:
            return {"location": "westus2", "tags": {"owner": "old"}}
        if args[:2] == ["group", "update"]:
            return {"name": "rg-platform"}
        raise AssertionError(args)
    monkeypatch.setattr(cli, "run", fake_run)
    result = cli.ensure_resource_group("rg-platform", "westus2", {"owner": "new", "env": "dev"})
    assert result["status"] == "tags_updated"
    assert any(arg == "tags.owner=new" for arg in calls[-1])


def test_existing_resource_group_region_drift_fails_closed(monkeypatch):
    cli = AzureCLI()
    def fake_run(args, **kwargs):
        if args[:2] == ["group", "exists"]:
            return "true"
        return {"location": "eastus", "tags": {}}
    monkeypatch.setattr(cli, "run", fake_run)
    with pytest.raises(RuntimeError, match="different Azure region"):
        cli.ensure_resource_group("rg-platform", "westus2")


def test_federated_credential_drift_fails_closed(monkeypatch):
    cli = AzureCLI()
    def fake_run(args, **kwargs):
        return [{"name": "github-dev-runtime", "issuer": "wrong",
                 "subject": "repo:o/r:environment:dev", "audiences": ["api://AzureADTokenExchange"]}]
    monkeypatch.setattr(cli, "run", fake_run)
    with pytest.raises(RuntimeError, match="different issuer/subject/audience"):
        cli.ensure_federated_credential(app_object_id="app", name="github-dev-runtime",
                                        issuer="https://token.actions.githubusercontent.com",
                                        subject="repo:o/r:environment:dev")


def test_deploy_azure_ml_skips_extension_install_when_present_and_passes_rg(monkeypatch):
    cli = AzureCLI()
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[:2] == ["extension", "show"]:
            return {"name": "ml"}
        return {"provisioning_state": "Succeeded"}

    monkeypatch.setattr(cli, "run", fake_run)
    cli.deploy_azure_ml(
        endpoint="ep",
        deployment="blue",
        image="reg.azurecr.io/app@sha256:" + "a" * 64,
        resource_group="rg-dev",
    )
    assert calls[0] == ["extension", "show", "--name", "ml"]
    assert all(call[:2] != ["extension", "add"] for call in calls)
    assert "--resource-group" in calls[1]
    assert "rg-dev" in calls[1]
