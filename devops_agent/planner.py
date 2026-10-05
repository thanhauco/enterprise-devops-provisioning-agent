from datetime import datetime, timezone
from hashlib import sha256
import json
from .models import ProvisioningConfig


def build_plan(config: ProvisioningConfig) -> dict:
    """Build a deterministic action description (except generated_at and plan_id)."""
    actions = [
        {"type": "github.create_repository", "visibility": config.project.visibility},
        {"type": "github.configure_default_branch", "branch": config.github.default_branch},
        {"type": "github.create_ruleset", "target": config.github.default_branch,
         "ruleset": config.github.ruleset.model_dump()},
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
        {"type": "validation.verify_governance_and_ci"},
    ]
    fingerprint = sha256(json.dumps(actions, sort_keys=True).encode()).hexdigest()
    return {
        "schema_version": "1.0",
        "plan_id": fingerprint,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "dry-run",
        "project": config.project.name,
        "repository": f"{config.github.owner}/{config.github.repository}",
        "actions": actions,
        "requires_human_approval": True,
        "policy": "least-privilege; private-by-default; production approval required",
    }
