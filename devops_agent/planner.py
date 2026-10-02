from datetime import datetime, timezone
from .models import ProvisioningConfig


def build_plan(config: ProvisioningConfig) -> dict:
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "dry-run",
        "project": config.project.name,
        "repository": f"{config.github.owner}/{config.github.repository}",
        "actions": [
            {"type": "github.create_repository", "visibility": config.project.visibility},
            {"type": "github.configure_default_branch", "branch": config.github.default_branch},
            {"type": "github.create_ruleset", "target": config.github.default_branch},
            *[
                {"type": "github.create_environment", "name": env.name,
                 "reviewers": env.required_reviewers,
                 "deployment_branches": env.deployment_branches}
                for env in config.github.environments
            ],
            {"type": "github.commit_scaffold", "enabled": config.github.create_initial_files},
            {"type": "azure.configure_oidc", "environments": ["dev", "qa", "staging", "production"],
             "note": "Requires Entra federated credentials and scoped RBAC bootstrap."},
            {"type": "azure.terraform_plan", "target": config.deployment.target},
            {"type": "validation.verify_governance_and_ci"}
        ],
        "requires_human_approval": True,
        "policy": "least-privilege; private-by-default; production approval required"
    }
