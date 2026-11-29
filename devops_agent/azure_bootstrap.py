"""Create resource groups, environment-specific GitHub OIDC trust, and scoped RBAC."""
from __future__ import annotations

import os
from typing import Any

from .adapters.azure_cli import AzureCLI
from .audit import record_event
from .models import ProvisioningConfig
from .policy import validate_policy


def _validate_mutation_request(config: ProvisioningConfig) -> None:
    errors = validate_policy(config)
    if errors:
        raise ValueError("Policy validation failed: " + "; ".join(errors))
    if os.getenv("PROVISIONING_ALLOW_MUTATIONS", "false").lower() != "true":
        raise PermissionError("Set PROVISIONING_ALLOW_MUTATIONS=true after reviewing Azure scopes")


def bootstrap_oidc(config: ProvisioningConfig, *, owner: str, repository: str,
                   azure: AzureCLI | None = None) -> dict[str, Any]:
    """Pre-create resource groups and configure runtime + Terraform workload identities."""
    _validate_mutation_request(config)
    if owner != config.github.owner or repository != config.github.repository:
        raise ValueError("Azure bootstrap owner/repository must match the reviewed configuration")
    cli = azure or AzureCLI()
    cli.select_subscription(config.azure.subscription_id, config.azure.tenant_id)
    results = []
    for name in ("dev", "qa", "staging", "production"):
        env = config.azure.environments[name]
        tags = {"environment": name, "cost_center": config.project.cost_center,
                "data_classification": config.project.data_classification,
                "managed_by": "enterprise-devops-agent"}
        resource_group = cli.ensure_resource_group(env.resource_group, config.azure.location, tags)
        subject = f"repo:{owner}/{repository}:environment:{name}"
        runtime_credential = cli.ensure_federated_credential(
            app_object_id=env.azure_app_object_id or "", name=f"github-{name}-runtime",
            issuer=config.azure.github_oidc_issuer, subject=subject)
        terraform_credential = cli.ensure_federated_credential(
            app_object_id=env.terraform_app_object_id or "",
            name=f"github-{name}-terraform", issuer=config.azure.github_oidc_issuer,
            subject=subject)
        deployment_role = {
            "container-apps": "Container Apps Contributor",
            "app-service": "Website Contributor",
            "aks": "Azure Kubernetes Service RBAC Writer",
            "azure-ml": "AzureML Data Scientist",
        }.get(config.deployment.target)
        if not deployment_role:
            raise ValueError("Select a deployment target before assigning Azure roles")
        scope = f"/subscriptions/{config.azure.subscription_id}/resourceGroups/{env.resource_group}"
        runtime_role: dict[str, Any] | list[dict[str, Any]]
        if config.deployment.target == "aks":
            cluster_name = env.aks_cluster or config.deployment.aks_cluster
            if not cluster_name:
                raise ValueError(f"AKS cluster name is required for {name}")
            runtime_scope = cli.aks_resource_id(env.resource_group, cluster_name)
            runtime_role = [
                cli.ensure_role_assignment(principal_id=env.principal_object_id or "",
                                           role="Azure Kubernetes Service Cluster User Role",
                                           scope=runtime_scope),
                cli.ensure_role_assignment(principal_id=env.principal_object_id or "",
                                           role="Azure Kubernetes Service RBAC Writer",
                                           scope=runtime_scope),
            ]
        else:
            runtime_role = cli.ensure_role_assignment(
                principal_id=env.principal_object_id or "", role=deployment_role, scope=scope)
        terraform_contributor = cli.ensure_role_assignment(
            principal_id=env.terraform_principal_object_id or "", role="Contributor", scope=scope)
        terraform_rbac_admin = cli.ensure_role_assignment(
            principal_id=env.terraform_principal_object_id or "",
            role="Role Based Access Control Administrator", scope=scope)
        results.append({
            "environment": name,
            "resource_group": resource_group,
            "runtime_federated_credential": runtime_credential,
            "terraform_federated_credential": terraform_credential,
            "runtime_role_assignment": runtime_role,
            "terraform_contributor_assignment": terraform_contributor,
            "terraform_rbac_admin_assignment": terraform_rbac_admin,
            "scope": scope,
        })
    record_event("azure.oidc_bootstrap.completed", details={
        "repository": f"{owner}/{repository}",
        "environments": [item["environment"] for item in results],
    })
    return {"status": "oidc_bootstrapped", "environments": results,
            "next_step": "Apply DEV Terraform, then run bootstrap-acr before building images or applying other environments."}


def bootstrap_acr_access(config: ProvisioningConfig, *, azure: AzureCLI | None = None) -> dict[str, Any]:
    """Grant DEV image-push and non-DEV Terraform read/RBAC rights on the shared ACR."""
    _validate_mutation_request(config)
    cli = azure or AzureCLI()
    cli.select_subscription(config.azure.subscription_id, config.azure.tenant_id)
    registry_name = config.deployment.container_registry.removeprefix("https://").split(".")[0]
    registry_id = cli.acr_resource_id(registry_name)
    dev = config.azure.environments["dev"]
    push = cli.ensure_role_assignment(principal_id=dev.principal_object_id or "",
                                      role="AcrPush", scope=registry_id)
    terraform_roles = []
    for name in ("qa", "staging", "production"):
        env = config.azure.environments[name]
        reader = cli.ensure_role_assignment(principal_id=env.terraform_principal_object_id or "",
                                            role="Reader", scope=registry_id)
        rbac = cli.ensure_role_assignment(
            principal_id=env.terraform_principal_object_id or "",
            role="Role Based Access Control Administrator", scope=registry_id)
        terraform_roles.append({"environment": name, "reader": reader, "rbac_admin": rbac})
    record_event("azure.acr_access_bootstrap.completed", details={
        "registry": registry_name, "terraform_environments": ["qa", "staging", "production"]})
    return {"status": "acr_access_bootstrapped", "registry": registry_name,
            "dev_acr_push": push, "terraform_acr_roles": terraform_roles}
