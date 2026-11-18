"""Safely render ephemeral Terraform backend and variable files from GitHub env vars."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENTS = {"dev", "qa", "staging", "production"}


def required(name: str, pattern: str | None = None) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Required environment variable {name} is missing")
    if pattern and not re.fullmatch(pattern, value):
        raise SystemExit(f"Environment variable {name} has an invalid format")
    if "\n" in value or "\r" in value:
        raise SystemExit(f"Environment variable {name} must be a single line")
    return value


def hcl_string(value: str) -> str:
    # JSON string syntax is a valid HCL quoted-string representation.
    return json.dumps(value)


def main() -> None:
    env = required("ENVIRONMENT", r"dev|qa|staging|production")
    state_rg = required("STATE_RESOURCE_GROUP", r"[A-Za-z0-9._()-]{1,90}")
    storage = required("STATE_STORAGE_ACCOUNT", r"[a-z0-9]{3,24}")
    container = required("STATE_CONTAINER", r"[a-z0-9-]{3,63}")
    tenant = required("AZURE_TENANT_ID")
    subscription = required("AZURE_SUBSCRIPTION_ID")
    client = required("TF_AZURE_CLIENT_ID")
    resource_group = required("AZURE_RESOURCE_GROUP", r"[A-Za-z0-9._()-]{1,90}")
    acr = required("ACR_NAME", r"[a-z0-9]{5,50}")
    acr_rg = required("SHARED_ACR_RESOURCE_GROUP", r"[A-Za-z0-9._()-]{1,90}")
    app_name = required("CONTAINER_APP_NAME", r"[a-zA-Z0-9][a-zA-Z0-9-]{1,30}")
    key_vault = required("KEY_VAULT_NAME", r"[a-zA-Z0-9-]{3,24}")
    cost_center = required("COST_CENTER")
    classification = required("DATA_CLASSIFICATION", r"public|internal|confidential|restricted")
    ingress_raw = os.environ.get("INGRESS_EXTERNAL_ENABLED", "false").strip().lower()
    if ingress_raw not in {"true", "false"}:
        raise SystemExit("INGRESS_EXTERNAL_ENABLED must be true or false")

    generated = ROOT / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    backend = "\n".join([
        f"resource_group_name  = {hcl_string(state_rg)}",
        f"storage_account_name = {hcl_string(storage)}",
        f"container_name       = {hcl_string(container)}",
        f"key                  = {hcl_string(f'ai-platform/{env}.tfstate')}",
        "use_azuread_auth     = true",
        "use_oidc             = true",
        f"tenant_id            = {hcl_string(tenant)}",
        f"subscription_id      = {hcl_string(subscription)}",
        f"client_id            = {hcl_string(client)}",
        "",
    ])
    create_acr = "true" if env == "dev" else "false"
    tfvars = "\n".join([
        f"resource_group_name = {hcl_string(resource_group)}",
        f"acr_name = {hcl_string(acr)}",
        f"create_acr = {create_acr}",
        f"acr_resource_group_name = {hcl_string(acr_rg)}",
        f"environment = {hcl_string(env)}",
        f"container_app_name = {hcl_string(app_name)}",
        f"key_vault_name = {hcl_string(key_vault)}",
        f"tenant_id = {hcl_string(tenant)}",
        f"subscription_id = {hcl_string(subscription)}",
        f"client_id = {hcl_string(client)}",
        "use_oidc = true",
        f"ingress_external_enabled = {ingress_raw}",
        "tags = {",
        f"  cost_center = {hcl_string(cost_center)}",
        f"  data_classification = {hcl_string(classification)}",
        '  owner = "platform-engineering"',
        "}",
        "",
    ])
    (generated / "backend.hcl").write_text(backend, encoding="utf-8")
    (generated / "environment.auto.tfvars").write_text(tfvars, encoding="utf-8")
    print(f"Rendered Terraform configuration for {env}; secrets are not written to stdout.")


if __name__ == "__main__":
    main()
