from devops_agent.azure_bootstrap import bootstrap_acr_access, bootstrap_oidc


class FakeAzure:
    def __init__(self):
        self.calls = []

    def ensure_resource_group(self, name, location, tags):
        self.calls.append(("resource_group", name))
        return {"status": "created"}

    def select_subscription(self, subscription_id, tenant_id):
        self.calls.append(("subscription", subscription_id, tenant_id))

    def ensure_federated_credential(self, **kwargs):
        self.calls.append(("federation", kwargs["subject"]))
        return {"status": "created"}

    def ensure_role_assignment(self, **kwargs):
        self.calls.append(("role", kwargs["role"], kwargs["scope"]))
        return {"status": "created"}

    def acr_resource_id(self, registry_name):
        self.calls.append(("acr", registry_name))
        return "/subscriptions/test/resourceGroups/shared/providers/Microsoft.ContainerRegistry/registries/shared"


def test_bootstrap_creates_four_oidc_subjects_and_scoped_roles(config, monkeypatch):
    config.github.owner = "example-org"
    config.project.cost_center = "CC-42"
    config.github.environments[2].required_reviewers = ["team:platform"]
    config.github.environments[2].prevent_self_review = True
    config.github.environments[3].required_reviewers = ["team:production"]
    config.github.environments[3].prevent_self_review = True
    config.azure.tenant_id = "tenant-id"
    config.azure.subscription_id = "subscription-id"
    config.deployment.target = "container-apps"
    config.deployment.container_registry = "shared.azurecr.io"
    config.deployment.container_app_name = "sample-app"
    for environment in config.azure.environments.values():
        environment.azure_client_id = "client-id"
        environment.azure_app_object_id = "app-object-id"
        environment.principal_object_id = "principal-id"
        environment.terraform_client_id = "terraform-client-id"
        environment.terraform_app_object_id = "terraform-app-object-id"
        environment.terraform_principal_object_id = "terraform-principal-id"
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    fake = FakeAzure()
    result = bootstrap_oidc(config, owner="example-org", repository=config.github.repository, azure=fake)
    assert result["status"] == "oidc_bootstrapped"
    subjects = [call[1] for call in fake.calls if call[0] == "federation"]
    expected = [f"repo:example-org/{config.github.repository}:environment:{env}"
                for env in ("dev", "qa", "staging", "production")]
    assert all(subjects.count(subject) == 2 for subject in expected)
    assert len(subjects) == 8
    assert any(call[0] == "role" and call[1] == "Contributor" for call in fake.calls)
    assert any(call[0] == "role" and call[1] == "Role Based Access Control Administrator"
               for call in fake.calls)


def test_acr_bootstrap_assigns_push_and_shared_registry_terraform_roles(config, monkeypatch):
    config.github.owner = "example-org"
    config.project.cost_center = "CC-42"
    config.github.environments[2].required_reviewers = ["team:platform"]
    config.github.environments[2].prevent_self_review = True
    config.github.environments[3].required_reviewers = ["team:production"]
    config.github.environments[3].prevent_self_review = True
    config.azure.tenant_id = "tenant-id"
    config.azure.subscription_id = "subscription-id"
    config.deployment.target = "container-apps"
    config.deployment.container_registry = "shared.azurecr.io"
    config.deployment.container_app_name = "sample-app"
    for environment in config.azure.environments.values():
        environment.azure_client_id = "client-id"
        environment.azure_app_object_id = "app-object-id"
        environment.principal_object_id = "principal-id"
        environment.terraform_client_id = "terraform-client-id"
        environment.terraform_app_object_id = "terraform-app-object-id"
        environment.terraform_principal_object_id = "terraform-principal-id"
    monkeypatch.setenv("PROVISIONING_ALLOW_MUTATIONS", "true")
    result = bootstrap_acr_access(config, azure=FakeAzure())
    assert result["status"] == "acr_access_bootstrapped"
    assert result["dev_acr_push"]["status"] == "created"
    assert len(result["terraform_acr_roles"]) == 3
