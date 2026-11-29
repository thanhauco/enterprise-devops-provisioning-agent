"""Guarded, idempotent provisioning orchestration."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .audit import record_event
from .github_client import GitHubClient
from .models import ProvisioningConfig
from .planner import build_plan
from .policy import validate_policy


def _ruleset_payload(config: ProvisioningConfig) -> dict[str, Any]:
    rules = [
        {"type": "pull_request", "parameters": {
            "required_approving_review_count": config.github.ruleset.required_approvals,
            "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": config.github.ruleset.require_code_owner_review,
            "require_last_push_approval": True,
            "required_review_thread_resolution": config.github.ruleset.require_conversation_resolution,
        }},
        {"type": "required_status_checks", "parameters": {
            "strict_required_status_checks_policy": True,
            "do_not_enforce_on_create": False,
            "required_status_checks": [{"context": name} for name in config.github.ruleset.required_checks],
        }},
    ]
    if config.github.ruleset.block_force_pushes:
        rules.append({"type": "non_fast_forward"})
    if config.github.ruleset.block_deletions:
        rules.append({"type": "deletion"})
    return {"name": "enterprise-main-protection", "target": "branch", "source_type": "Repository",
            "enforcement": "active", "conditions": {"ref_name": {"include": [
                f"refs/heads/{config.github.default_branch}"], "exclude": []}}, "rules": rules}


def _template_files() -> tuple[dict[str, str], set[str]]:
    root = Path(__file__).resolve().parent.parent / "templates" / "repository"
    result: dict[str, str] = {}
    executable: set[str] = set()
    ignored_parts = {
        ".git", ".venv", "__pycache__", ".terraform",
        ".ruff_cache", ".pytest_cache", ".mypy_cache", "generated",
    }
    for path in root.rglob("*"):
        if not path.is_file() or ignored_parts.intersection(path.parts):
            continue
        if path.suffix in {".pyc", ".pyo", ".tfstate", ".tfstate.backup"}:
            continue
        relative = path.relative_to(root).as_posix()
        try:
            result[relative] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"Repository scaffold contains a non-UTF-8 file: {relative}") from exc
        if path.stat().st_mode & 0o111:
            executable.add(relative)
    return result, executable


def apply_plan(config: ProvisioningConfig, plan_path: str, *, client: GitHubClient | None = None,
               approval_token: str | None = None) -> dict[str, Any]:
    """Apply GitHub resources only after explicit mutation flag, policy and plan checks."""
    if os.getenv("PROVISIONING_ALLOW_MUTATIONS", "false").lower() != "true":
        raise PermissionError("Set PROVISIONING_ALLOW_MUTATIONS=true after reviewing the plan")
    path = Path(plan_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Plan file not found: {path}")
    plan = json.loads(path.read_text(encoding="utf-8"))
    expected_repo = f"{config.github.owner}/{config.github.repository}"
    if plan.get("repository") != expected_repo:
        raise ValueError("Plan repository does not match current configuration")
    if plan.get("plan_id") != build_plan(config)["plan_id"]:
        raise ValueError("Plan fingerprint does not match current configuration; regenerate the plan")
    errors = validate_policy(config)
    if errors:
        raise ValueError("Policy validation failed: " + "; ".join(errors))
    if not approval_token:
        raise PermissionError("A signed provisioning approval token is required")
    if approval_token:
        from .approvals import verify_approval
        verify_approval(approval_token, f"provision:{expected_repo}:{plan['plan_id']}")

    owns_client = client is None
    gh = client or GitHubClient()
    completed: list[str] = []
    try:
        repo = gh.create_repository(config.github.owner, config.github.repository,
                                    config.project.description, config.project.visibility)
        completed.append("github.repository")
        gh.set_default_branch(config.github.owner, config.github.repository, config.github.default_branch)
        completed.append("github.default_branch")
        gh.create_ruleset(config.github.owner, config.github.repository, _ruleset_payload(config))
        completed.append("github.ruleset")
        for env in config.github.environments:
            gh.create_environment(config.github.owner, config.github.repository, env.name,
                                  env.required_reviewers, env.deployment_branches,
                                  prevent_self_review=env.prevent_self_review)
            completed.append(f"github.environment.{env.name}")
        if config.github.create_initial_files:
            files, executable_paths = _template_files()
            gh.commit_scaffold(config.github.owner, config.github.repository,
                               config.github.default_branch, files,
                               executable_paths=executable_paths)
            completed.append("github.initial_scaffold")
    finally:
        if owns_client:
            gh.close()
    record_event("github.provisioning.completed", details={"repository": expected_repo,
                  "completed": completed, "plan_id": plan["plan_id"]})
    return {"repository_url": repo.get("html_url"), "created_or_updated": completed,
            "status": "github_provisioned", "next_steps": [
                "Run Azure bootstrap with environment-specific app object IDs",
                "Review and apply saved Terraform plan",
                "Build, scan, sign, and publish an immutable image digest",
                "Promote the same digest through DEV, QA, STAGING, and PRODUCTION"],
            "note": "Azure operations are separate guarded phases and are not silently run by GitHub apply."}
