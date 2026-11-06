from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Any
from .models import ProvisioningConfig


def build_plan(config: ProvisioningConfig) -> dict[str, Any]:
    """Build a stable, reviewable plan; the fingerprint excludes its timestamp."""
    actions = [
        {"type": "github.ensure_repository", "visibility": config.project.visibility},
        {"type": "github.configure_default_branch", "branch": config.github.default_branch},
        {"type": "github.apply_ruleset", "ruleset": config.github.ruleset.model_dump()},
        *[{"type": "github.configure_environment", "name": env.name,
           "reviewers": env.required_reviewers, "deployment_branches": env.deployment_branches,
           "prevent_self_review": env.prevent_self_review}
          for env in config.github.environments],
        {"type": "github.commit_scaffold", "enabled": config.github.create_initial_files},
        {"type": "azure.configure_oidc", "issuer": config.azure.github_oidc_issuer,
         "environments": list(config.azure.environments)},
        {"type": "azure.terraform_plan", "target": config.deployment.target},
        {"type": "pipeline.build_and_scan_image", "registry": config.deployment.container_registry,
         "image": config.deployment.image_name},
        {"type": "pipeline.promote_immutable_digest", "environments": ["dev", "qa", "staging", "production"]},
        {"type": "observability.configure_audit_and_health"},
    ]
    repository = f"{config.github.owner}/{config.github.repository}"
    fingerprint_payload = {
        "repository": repository,
        "project": config.project.model_dump(mode="json"),
        "github": config.github.model_dump(mode="json"),
        "azure": config.azure.model_dump(mode="json"),
        "deployment": config.deployment.model_dump(mode="json"),
        "approvals": config.approvals.model_dump(mode="json"),
        "llm": config.llm.model_dump(mode="json"),
        "actions": actions,
    }
    fingerprint = sha256(json.dumps(fingerprint_payload, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()
    return {
        "schema_version": "2.0", "plan_id": fingerprint,
        "generated_at": datetime.now(timezone.utc).isoformat(), "mode": "dry-run",
        "project": config.project.name,
        "repository": repository,
        "actions": actions, "requires_human_approval": True,
        "policy": "least-privilege; private-by-default; immutable artifact promotion; production approval",
    }
