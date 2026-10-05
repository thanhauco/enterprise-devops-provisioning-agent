from .models import ProvisioningConfig

REQUIRED_ENVIRONMENTS = ["dev", "qa", "staging", "production"]


def validate_policy(config: ProvisioningConfig) -> list[str]:
    """Return policy violations; this function never performs external mutations."""
    errors: list[str] = []
    names = [e.name for e in config.github.environments]
    if names != REQUIRED_ENVIRONMENTS:
        errors.append(f"Environments must be ordered exactly as {REQUIRED_ENVIRONMENTS}")
    if config.project.visibility == "public":
        errors.append("Public repository requires separate explicit security approval")
    if not config.approvals.production_required:
        errors.append("Production approval cannot be disabled by project config")
    if not config.deployment.promote_same_digest:
        errors.append("Promotion must use the same immutable artifact digest")
    if config.deployment.target == "manual":
        errors.append("Deployment target is manual; CD deployment step remains an explicit TODO")
    for key in ("tenant_id", "subscription_id"):
        value = getattr(config.azure, key)
        if value.startswith("REPLACE_"):
            errors.append(f"Azure {key} is not configured")
    if config.github.owner.startswith("REPLACE_"):
        errors.append("GitHub owner is not configured")
    if config.github.default_branch != "main":
        errors.append("The baseline workflow and branch protections require main as default branch")
    if config.github.ruleset.required_approvals < 1:
        errors.append("At least one pull request approval is required")
    for env in config.github.environments:
        if env.name == "production" and not env.required_reviewers:
            errors.append("Production environment requires at least one reviewer")
        if not env.deployment_branches:
            errors.append(f"Environment {env.name} must restrict deployment branches")
    return errors
