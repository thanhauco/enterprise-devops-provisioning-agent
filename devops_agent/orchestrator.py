import json
import os
from pathlib import Path
from typing import Any

from .github_client import GitHubClient
from .models import ProvisioningConfig
from .planner import build_plan
from .policy import validate_policy


def apply_plan(
    config: ProvisioningConfig,
    plan_path: str,
    *,
    client: GitHubClient | None = None,
) -> dict[str, Any]:
    """Apply the supported GitHub repository action; report unsupported work explicitly."""
    if os.getenv("PROVISIONING_ALLOW_MUTATIONS", "false").lower() != "true":
        raise PermissionError("Set PROVISIONING_ALLOW_MUTATIONS=true after review")
    path = Path(plan_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Plan file not found: {path}")
    plan = json.loads(path.read_text(encoding="utf-8"))
    expected_repo = f"{config.github.owner}/{config.github.repository}"
    if plan.get("repository") != expected_repo:
        raise ValueError("Plan repository does not match current configuration")
    errors = validate_policy(config)
    if errors:
        raise ValueError("Policy validation failed: " + "; ".join(errors))
    expected_plan = build_plan(config)
    if plan.get("plan_id") != expected_plan["plan_id"]:
        raise ValueError("Plan fingerprint does not match current configuration; regenerate the plan")

    owns_client = client is None
    gh = client or GitHubClient()
    try:
        repo = gh.create_repository(
            config.github.owner, config.github.repository,
            config.project.description, config.project.visibility,
        )
    finally:
        if owns_client:
            gh.close()
    return {
        "repository_url": repo.get("html_url"),
        "created": ["repository"],
        "pending": ["ruleset configuration", "environment protection", "initial scaffold commit",
                    "Azure Entra OIDC federation and RBAC", "Terraform apply", "deployment adapter"],
        "status": "partially_provisioned",
        "warning": "Only GitHub repository creation is implemented; pending steps require adapters.",
    }
