import json
import os
from pathlib import Path
from .models import ProvisioningConfig
from .planner import build_plan
from .policy import validate_policy
from .github_client import GitHubClient


def apply_plan(config: ProvisioningConfig, plan_path: str) -> dict:
    if os.getenv("PROVISIONING_ALLOW_MUTATIONS", "false").lower() != "true":
        raise PermissionError("Set PROVISIONING_ALLOW_MUTATIONS=true after review")
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    if plan.get("repository") != f"{config.github.owner}/{config.github.repository}":
        raise ValueError("Plan repository does not match current configuration")
    errors = validate_policy(config)
    if errors:
        raise ValueError("Policy validation failed: " + "; ".join(errors))

    # Explicit confirmation is enforced by CLI. Only GitHub repository creation
    # is implemented in this first adapter; remaining operations are reported.
    gh = GitHubClient()
    repo = gh.create_repository(
        config.github.owner, config.github.repository,
        config.project.description, config.project.visibility
    )
    return {
        "repository_url": repo.get("html_url"),
        "created": ["repository"],
        "pending": [
            "ruleset configuration",
            "environment reviewer ID resolution and environment protection",
            "initial scaffold commit",
            "Azure Entra OIDC federation and RBAC",
            "Terraform apply",
            "deployment target adapter"
        ],
        "status": "partially_provisioned"
    }
