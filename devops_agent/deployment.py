"""Digest-pinned deployment and promotion with environment gates and rollback history."""
from __future__ import annotations

import json
import os
import re
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

from .adapters.azure_cli import AzureCLI
from .audit import record_event
from .models import EnvironmentName, ProvisioningConfig

DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
ORDER = ["dev", "qa", "staging", "production"]


def _history_path() -> Path:
    return Path(os.getenv("DEPLOYMENT_HISTORY_PATH", "./var/deployments.jsonl")).expanduser()


def _blob_client() -> Any | None:
    blob_url = os.getenv("DEPLOYMENT_HISTORY_BLOB_URL")
    if not blob_url:
        return None
    try:
        from azure.identity import DefaultAzureCredential
        from azure.storage.blob import BlobClient
    except ImportError as exc:
        raise RuntimeError("Install the azure optional dependencies for blob-backed deployment history") from exc
    return BlobClient.from_blob_url(blob_url, credential=DefaultAzureCredential())


def _history() -> list[dict[str, Any]]:
    blob = _blob_client()
    if blob is not None:
        from azure.core.exceptions import ResourceNotFoundError
        try:
            raw = blob.download_blob().readall().decode("utf-8")
        except ResourceNotFoundError:
            return []
        return [json.loads(line) for line in raw.splitlines() if line.strip()]
    path = _history_path()
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _append_history(event: dict[str, Any]) -> None:
    blob = _blob_client()
    line = json.dumps(event, sort_keys=True, default=str) + "\n"
    if blob is None:
        path = _history_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as stream:
            if fcntl is not None:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                stream.write(line)
                stream.flush()
            finally:
                if fcntl is not None:
                    with suppress(OSError):
                        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        return
    from azure.core import MatchConditions
    from azure.core.exceptions import (
        ResourceExistsError,
        ResourceModifiedError,
        ResourceNotFoundError,
    )
    for attempt in range(3):
        try:
            downloader = blob.download_blob()
            current = downloader.readall().decode("utf-8")
            etag = downloader.properties.etag
            blob.upload_blob(current + line, overwrite=True, etag=etag,
                             match_condition=MatchConditions.IfNotModified)
            return
        except ResourceNotFoundError:
            try:
                blob.upload_blob(line, overwrite=False)
                return
            except (ResourceModifiedError, ResourceExistsError):
                if attempt == 2:
                    raise
        except ResourceModifiedError:
            if attempt == 2:
                raise
    raise RuntimeError("Could not append deployment history after concurrent updates")


def _image(config: ProvisioningConfig, digest: str) -> str:
    registry = config.deployment.container_registry.removeprefix("https://").rstrip("/")
    return f"{registry}/{config.deployment.image_name}@{digest}"


def deploy(config: ProvisioningConfig, environment: str, digest: str, *, approval_token: str | None = None,
           azure: AzureCLI | None = None) -> dict[str, Any]:
    if os.getenv("PROVISIONING_ALLOW_MUTATIONS", "false").lower() != "true":
        raise PermissionError("Set PROVISIONING_ALLOW_MUTATIONS=true after reviewing deployment target")
    if environment not in ORDER:
        raise ValueError(f"Unknown environment: {environment}")
    if not DIGEST_RE.fullmatch(digest):
        raise ValueError("Image must be supplied as immutable sha256 digest")
    if not config.deployment.promote_same_digest:
        raise ValueError("Immutable digest promotion is mandatory")
    if environment in ("staging", "production"):
        if environment == "production" and not config.approvals.production_required:
            raise PermissionError("Production approval cannot be disabled")
        environment_config = next((item for item in config.github.environments
                                   if item.name == environment), None)
        reviewers = environment_config.required_reviewers if environment_config else []
        if (not reviewers or any(item.startswith("REPLACE_") for item in reviewers)
                or not approval_token):
            raise PermissionError(f"{environment.title()} deployment requires configured reviewers and an approval token")
        from .approvals import verify_approval
        verify_approval(approval_token, f"deploy:{config.project.name}:{environment}:{digest}")
    history = _history()
    prior = [item for item in history if item.get("project") == config.project.name
             and item.get("digest") == digest]
    required_predecessor = {"qa": "dev", "staging": "qa", "production": "staging"}.get(environment)
    if required_predecessor and not any(item["environment"] == required_predecessor for item in prior):
        raise PermissionError(f"Promote the same digest through {required_predecessor} before {environment}")
    cli = azure or AzureCLI()
    if hasattr(cli, "select_subscription"):
        cli.select_subscription(config.azure.subscription_id, config.azure.tenant_id)
    azure_env = config.azure.environments.get(cast(EnvironmentName, environment))
    if azure_env is None:
        raise ValueError(f"Azure identity/runtime configuration is missing for {environment}")
    image = _image(config, digest)
    target = config.deployment.target
    if target == "container-apps":
        name = azure_env.runtime_name or config.deployment.container_app_name
        if not name:
            raise ValueError("Container App name is missing")
        cli.deploy_container_app(name=name, resource_group=azure_env.resource_group, image=image)
    elif target == "app-service":
        name = azure_env.runtime_name or config.deployment.app_service_name
        if not name:
            raise ValueError("App Service name is missing")
        cli.deploy_app_service(name=name, resource_group=azure_env.resource_group, image=image)
    elif target == "aks":
        cli.deploy_aks(resource_group=azure_env.resource_group,
            cluster=azure_env.aks_cluster or config.deployment.aks_cluster or "",
            namespace=azure_env.aks_namespace or config.deployment.aks_namespace,
            deployment=azure_env.aks_deployment or config.deployment.aks_deployment or "",
            container=azure_env.aks_container or config.deployment.aks_container or "", image=image)
    elif target == "azure-ml":
        endpoint = config.deployment.azure_ml_endpoint
        deployment = azure_env.runtime_name or config.deployment.azure_ml_deployment
        if not endpoint or not deployment:
            raise ValueError("Azure ML endpoint and deployment are required")
        cli.deploy_azure_ml(endpoint=endpoint, deployment=deployment, image=image,
                            resource_group=azure_env.resource_group)
    else:
        raise ValueError("Manual deployment target cannot deploy")
    event = {"timestamp": datetime.now(UTC).isoformat(), "project": config.project.name,
             "environment": environment, "digest": digest, "image": image, "status": "deployed"}
    _append_history(event)
    record_event("deployment.completed", details={"environment": environment, "digest": digest})
    return {"status": "deployed", **event}


def rollback(config: ProvisioningConfig, environment: str, *, approval_token: str | None = None,
             azure: AzureCLI | None = None) -> dict[str, Any]:
    history = [item for item in _history() if item.get("project") == config.project.name
               and item.get("environment") == environment]
    if not history:
        raise ValueError(f"No previous deployment available for {environment}")
    current_digest = history[-1]["digest"]
    previous = next(
        (item["digest"] for item in reversed(history[:-1]) if item.get("digest") != current_digest),
        None,
    )
    if not previous:
        raise ValueError(f"No previous distinct deployment available for {environment}")
    return deploy(config, environment, previous, approval_token=approval_token, azure=azure)
