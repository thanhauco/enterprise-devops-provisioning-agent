"""Azure CLI adapter for federated credentials, scoped RBAC, and runtime deployments."""
from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from typing import Any, cast


class AzureCLI:
    def __init__(self, executable: str = "az") -> None:
        self.executable = executable

    def run(self, args: Sequence[str], *, json_output: bool = True, timeout: int = 900) -> Any:
        command = [self.executable, *args]
        if json_output and "-o" not in command and "--output" not in command:
            command += ["--output", "json"]
        result = subprocess.run(command, text=True, capture_output=True, timeout=timeout, check=False)
        if result.returncode:
            raise RuntimeError(f"Azure CLI failed ({result.returncode}): {' '.join(command)}\n{result.stderr}")
        if not json_output:
            return result.stdout
        return json.loads(result.stdout) if result.stdout.strip() else {}

    def ensure_resource_group(self, name: str, location: str,
                              tags: dict[str, str] | None = None) -> dict[str, Any]:
        exists = self.run(["group", "exists", "--name", name, "--output", "tsv"],
                          json_output=False).strip().lower()
        if exists == "true":
            group = self.run(["group", "show", "--name", name])
            if str(group.get("location", "")).lower() != location.lower():
                raise RuntimeError(f"Resource group {name} exists in a different Azure region")
            current_tags = group.get("tags") or {}
            changes = [f"tags.{key}={value}" for key, value in (tags or {}).items()
                       if current_tags.get(key) != value]
            if changes:
                self.run(["group", "update", "--name", name, "--set", *changes])
                return {"status": "tags_updated", "name": name}
            return {"status": "exists", "name": name}
        if exists != "false":
            raise RuntimeError(f"Unexpected Azure resource-group existence response: {exists!r}")
        args = ["group", "create", "--name", name, "--location", location]
        if tags:
            args.extend(["--tags", *[f"{key}={value}" for key, value in tags.items()]])
        return cast(dict[str, Any], self.run(args))

    def select_subscription(self, subscription_id: str, tenant_id: str | None = None) -> dict[str, Any]:
        self.run(["account", "set", "--subscription", subscription_id], json_output=False)
        account = cast(dict[str, Any], self.run(["account", "show"]))
        if account.get("id") != subscription_id:
            raise RuntimeError("Azure CLI is not using the configured subscription")
        if tenant_id and account.get("tenantId") != tenant_id:
            raise RuntimeError("Azure CLI is authenticated to a different tenant")
        return account

    def aks_resource_id(self, resource_group: str, cluster_name: str) -> str:
        result = self.run(["aks", "show", "--resource-group", resource_group, "--name", cluster_name,
                           "--query", "id", "--output", "tsv"], json_output=False)
        return str(result).strip()

    def acr_resource_id(self, registry_name: str) -> str:
        result = self.run(["acr", "show", "--name", registry_name, "--query", "id", "--output", "tsv"],
                          json_output=False)
        return str(result).strip()

    def ensure_federated_credential(self, *, app_object_id: str, name: str, issuer: str,
                                    subject: str, audience: str = "api://AzureADTokenExchange") -> dict[str, Any]:
        existing = self.run(["ad", "app", "federated-credential", "list", "--id", app_object_id])
        match = next((item for item in existing if item.get("name") == name), None)
        if match:
            expected_audiences = [audience]
            actual_audiences = match.get("audiences", [])
            if (match.get("issuer") == issuer and match.get("subject") == subject
                    and actual_audiences == expected_audiences):
                return {"status": "exists", "name": name}
            raise RuntimeError(f"Federated credential {name} exists with different issuer/subject/audience; reconcile manually")
        return cast(dict[str, Any], self.run(["ad", "app", "federated-credential", "create", "--id", app_object_id,
                                              "--parameters", json.dumps({"name": name, "issuer": issuer,
                                              "subject": subject, "audiences": [audience]})]))

    def ensure_role_assignment(self, *, principal_id: str, role: str, scope: str) -> dict[str, Any]:
        existing = self.run(["role", "assignment", "list", "--assignee-object-id", principal_id,
                             "--scope", scope])
        if any(item.get("roleDefinitionName", "").lower() == role.lower() for item in existing):
            return {"status": "exists", "role": role, "scope": scope}
        return cast(dict[str, Any], self.run(["role", "assignment", "create", "--assignee-object-id", principal_id,
                                              "--assignee-principal-type", "ServicePrincipal", "--role", role,
                                              "--scope", scope]))

    def deploy_container_app(self, *, name: str, resource_group: str, image: str) -> Any:
        return self.run(["containerapp", "update", "--name", name, "--resource-group", resource_group,
                         "--image", image])

    def deploy_app_service(self, *, name: str, resource_group: str, image: str) -> Any:
        return self.run(["webapp", "config", "container", "set", "--name", name,
                         "--resource-group", resource_group, "--docker-custom-image-name", image])

    def deploy_azure_ml(self, *, endpoint: str, deployment: str, image: str,
                        resource_group: str | None = None) -> Any:
        try:
            self.run(["extension", "show", "--name", "ml"])
        except RuntimeError:
            self.run(["extension", "add", "--name", "ml", "--yes"], timeout=900)
        args = ["ml", "online-deployment", "update", "--name", deployment,
                "--endpoint-name", endpoint, "--set", f"environment.image={image}"]
        if resource_group:
            args.extend(["--resource-group", resource_group])
        return self.run(args)

    def deploy_aks(self, *, resource_group: str, cluster: str, namespace: str,
                   deployment: str, container: str, image: str) -> Any:
        self.run(["aks", "get-credentials", "--resource-group", resource_group,
                  "--name", cluster, "--overwrite-existing"], json_output=False)
        update = subprocess.run(["kubectl", "-n", namespace, "set", "image",
                                 f"deployment/{deployment}", f"{container}={image}"],
                                text=True, capture_output=True, timeout=300, check=False)
        if update.returncode:
            raise RuntimeError(f"kubectl deployment update failed: {update.stderr}")
        rollout = subprocess.run(["kubectl", "-n", namespace, "rollout", "status",
                                  f"deployment/{deployment}", "--timeout=5m"],
                                 text=True, capture_output=True, timeout=360, check=False)
        if rollout.returncode:
            raise RuntimeError(f"Kubernetes rollout failed: {rollout.stderr}")
        return {"update": update.stdout, "rollout": rollout.stdout}
