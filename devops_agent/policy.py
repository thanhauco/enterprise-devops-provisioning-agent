from .models import ProvisioningConfig

REQUIRED_ENVIRONMENTS = ["dev", "qa", "staging", "production"]


def validate_policy(config: ProvisioningConfig) -> list[str]:
    """Deterministic deny-by-default policy validation; never performs external mutations."""
    errors: list[str] = []
    names = [e.name for e in config.github.environments]
    if names != REQUIRED_ENVIRONMENTS:
        errors.append(f"Environments must be ordered exactly as {REQUIRED_ENVIRONMENTS}")
    if set(config.azure.environments) != set(REQUIRED_ENVIRONMENTS):
        errors.append(f"Azure identities must be configured for {REQUIRED_ENVIRONMENTS}")
    if config.project.visibility == "public":
        errors.append("Public repository requires separate explicit security approval")
    if config.project.data_classification in ("confidential", "restricted") and config.project.visibility != "private":
        errors.append("Confidential/restricted data requires a private repository")
    if not config.approvals.production_required:
        errors.append("Production approval cannot be disabled by project config")
    if not config.approvals.destructive_changes_required:
        errors.append("Destructive provisioning must require signed human approval")
    if config.azure.github_oidc_issuer != "https://token.actions.githubusercontent.com":
        errors.append("GitHub OIDC issuer must be https://token.actions.githubusercontent.com")
    if config.project.cost_center.startswith("REPLACE_") or config.project.cost_center == "REPLACE_ME":
        errors.append("Project cost_center must be configured")
    if not config.deployment.promote_same_digest:
        errors.append("Promotion must use the same immutable artifact digest")
    if config.deployment.target == "manual":
        errors.append("Deployment target is manual; select a supported Azure runtime")
    if config.deployment.target == "container-apps" and not (
            config.deployment.container_app_name or all(
                env.runtime_name for env in config.azure.environments.values())):
        errors.append("Set deployment.container_app_name or runtime_name for all Container Apps environments")
    if config.deployment.target == "app-service" and not (
            config.deployment.app_service_name or all(
                env.runtime_name for env in config.azure.environments.values())):
        errors.append("Set deployment.app_service_name or runtime_name for all App Service environments")
    if config.deployment.target == "aks":
        for name, env in config.azure.environments.items():
            if not (env.aks_cluster or config.deployment.aks_cluster):
                errors.append(f"AKS cluster name is required for {name}")
            if not (env.aks_deployment or config.deployment.aks_deployment):
                errors.append(f"AKS deployment name is required for {name}")
            if not (env.aks_container or config.deployment.aks_container):
                errors.append(f"AKS container name is required for {name}")
    if config.deployment.target == "azure-ml":
        if not config.deployment.azure_ml_endpoint:
            errors.append("deployment.azure_ml_endpoint is required for Azure ML")
        if not (config.deployment.azure_ml_deployment or all(
                env.runtime_name for env in config.azure.environments.values())):
            errors.append("Set deployment.azure_ml_deployment or runtime_name for all Azure ML environments")
    for key in ("tenant_id", "subscription_id"):
        value = getattr(config.azure, key)
        if not value or value.startswith("REPLACE_"):
            errors.append(f"Azure {key} is not configured")
    if not config.github.owner or config.github.owner.startswith("REPLACE_"):
        errors.append("GitHub owner is not configured")
    if config.github.default_branch != "main":
        errors.append("The baseline workflow and branch protections require main as default branch")
    if config.github.ruleset.required_approvals < 1:
        errors.append("At least one pull request approval is required")
    if "quality" not in config.github.ruleset.required_checks:
        errors.append("Required checks must include the CI quality job")
    for gh_env in config.github.environments:
        if gh_env.name in ("staging", "production") and not gh_env.required_reviewers:
            errors.append(f"{gh_env.name.title()} environment requires at least one reviewer")
        if gh_env.name in ("staging", "production") and not gh_env.prevent_self_review:
            errors.append(f"{gh_env.name.title()} must prevent self-review")
        if any(reviewer.startswith("REPLACE_") for reviewer in gh_env.required_reviewers):
            errors.append(f"Reviewer placeholders must be replaced for {gh_env.name}")
        if not gh_env.deployment_branches:
            errors.append(f"Environment {gh_env.name} must restrict deployment branches")
        azure_env = config.azure.environments.get(gh_env.name)
        if azure_env:
            if not azure_env.resource_group or azure_env.resource_group.startswith("REPLACE_"):
                errors.append(f"Azure resource group for {gh_env.name} is not configured")
            if not azure_env.azure_client_id or azure_env.azure_client_id.startswith("REPLACE_"):
                errors.append(f"Azure client ID for {gh_env.name} is not configured")
            if not azure_env.azure_app_object_id or azure_env.azure_app_object_id.startswith("REPLACE_"):
                errors.append(f"Azure app object ID for {gh_env.name} is not configured")
            if not azure_env.principal_object_id or azure_env.principal_object_id.startswith("REPLACE_"):
                errors.append(f"Azure service principal object ID for {gh_env.name} is not configured")
            if not azure_env.terraform_client_id or azure_env.terraform_client_id.startswith("REPLACE_"):
                errors.append(f"Terraform client ID for {gh_env.name} is not configured")
            if not azure_env.terraform_app_object_id or azure_env.terraform_app_object_id.startswith("REPLACE_"):
                errors.append(f"Terraform app object ID for {gh_env.name} is not configured")
            if not azure_env.terraform_principal_object_id or azure_env.terraform_principal_object_id.startswith("REPLACE_"):
                errors.append(f"Terraform service principal object ID for {gh_env.name} is not configured")
    if not config.deployment.container_registry or config.deployment.container_registry.startswith("REPLACE_"):
        errors.append("Azure Container Registry login server is not configured")
    return errors
