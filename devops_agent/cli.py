from __future__ import annotations

import json
import os
from pathlib import Path

import typer
from rich import print

from .adapters.terraform import TerraformAdapter
from .approvals import issue_approval, verify_approval
from .azure_bootstrap import bootstrap_acr_access, bootstrap_oidc
from .config import load_config
from .deployment import deploy, rollback
from .orchestrator import apply_plan
from .planner import build_plan
from .policy import validate_policy
from .workflow import run_intake

app = typer.Typer(help="Policy-driven GitHub + Azure provisioning agent")


def _require_confirmation(confirmed: bool, message: str) -> None:
    if not confirmed:
        raise typer.BadParameter(message)


def _require_mutation_flag() -> None:
    if os.getenv("PROVISIONING_ALLOW_MUTATIONS", "false").lower() != "true":
        raise typer.BadParameter("Set PROVISIONING_ALLOW_MUTATIONS=true")


@app.command()
def plan(
    config: str = typer.Option(..., "--config"),
    out: str = typer.Option("plan.json", "--out"),
) -> None:
    cfg = load_config(config)
    errors = validate_policy(cfg)
    result = build_plan(cfg)
    result["policy_errors"] = errors
    output = Path(out).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result)
    print(f"[bold green]Plan written to {output}[/bold green]")
    if errors:
        raise typer.Exit(code=2)


@app.command()
def intake(
    requirements: str = typer.Option(..., "--requirements"),
    config: str = typer.Option(..., "--config"),
    use_llm: bool = typer.Option(False, "--use-llm"),
) -> None:
    print(run_intake(load_config(config), requirements, use_llm=use_llm))


@app.command("issue-approval")
def issue_approval_command(
    subject: str = typer.Option(..., "--subject"),
    ttl_seconds: int = typer.Option(900, "--ttl-seconds"),
) -> None:
    """Issue a local signed approval. Protect the HMAC secret and approval operator identity."""
    print(issue_approval(subject, ttl_seconds=ttl_seconds))


@app.command()
def apply(
    config: str = typer.Option(..., "--config"),
    plan_file: str = typer.Option(..., "--plan"),
    confirm: bool = typer.Option(False, "--confirm"),
    approval_token: str | None = typer.Option(None, "--approval-token"),
) -> None:
    _require_confirmation(confirm, "Pass --confirm after reviewing the plan")
    print(apply_plan(load_config(config), plan_file, approval_token=approval_token))


@app.command("bootstrap-azure")
def bootstrap_azure(
    config: str = typer.Option(..., "--config"),
    owner: str = typer.Option(..., "--owner"),
    repository: str = typer.Option(..., "--repository"),
    confirm: bool = typer.Option(False, "--confirm"),
) -> None:
    _require_confirmation(confirm, "Pass --confirm after reviewing environment identities and RBAC scopes")
    print(bootstrap_oidc(load_config(config), owner=owner, repository=repository))


@app.command("bootstrap-acr")
def bootstrap_acr(
    config: str = typer.Option(..., "--config"),
    confirm: bool = typer.Option(False, "--confirm"),
) -> None:
    _require_confirmation(confirm, "Pass --confirm after reviewing ACR role assignments")
    print(bootstrap_acr_access(load_config(config)))


@app.command("deploy")
def deploy_command(
    config: str = typer.Option(..., "--config"),
    environment: str = typer.Option(..., "--environment"),
    digest: str = typer.Option(..., "--digest"),
    confirm: bool = typer.Option(False, "--confirm"),
    approval_token: str | None = typer.Option(None, "--approval-token"),
) -> None:
    _require_confirmation(confirm, "Pass --confirm after reviewing the deployment")
    print(deploy(load_config(config), environment, digest, approval_token=approval_token))


@app.command("rollback")
def rollback_command(
    config: str = typer.Option(..., "--config"),
    environment: str = typer.Option(..., "--environment"),
    confirm: bool = typer.Option(False, "--confirm"),
    approval_token: str | None = typer.Option(None, "--approval-token"),
) -> None:
    _require_confirmation(confirm, "Pass --confirm after reviewing the rollback")
    print(rollback(load_config(config), environment, approval_token=approval_token))


@app.command("terraform-plan")
def terraform_plan(
    terraform_dir: str = typer.Option(..., "--terraform-dir"),
    out: str = typer.Option("artifacts/tfplan", "--out"),
    var_file: str | None = typer.Option(None, "--var-file"),
    backend_config: str | None = typer.Option(None, "--backend-config"),
) -> None:
    adapter = TerraformAdapter(terraform_dir)
    print(adapter.create_plan(out, var_file=var_file, backend_config=backend_config))


@app.command("terraform-apply")
def terraform_apply(
    terraform_dir: str = typer.Option(..., "--terraform-dir"),
    plan_file: str = typer.Option(..., "--plan-file"),
    sha256: str = typer.Option(..., "--sha256"),
    approval_token: str = typer.Option(..., "--approval-token"),
    backend_config: str | None = typer.Option(None, "--backend-config"),
    confirm: bool = typer.Option(False, "--confirm"),
) -> None:
    _require_confirmation(confirm, "Pass --confirm after reviewing the saved Terraform plan")
    _require_mutation_flag()
    verify_approval(approval_token, f"terraform-apply:{sha256}")
    adapter = TerraformAdapter(terraform_dir)
    print(adapter.apply_saved_plan(plan_file, sha256, backend_config=backend_config))


@app.command("terraform-destroy-plan")
def terraform_destroy_plan(
    terraform_dir: str = typer.Option(..., "--terraform-dir"),
    out: str = typer.Option("artifacts/destroy.tfplan", "--out"),
    backend_config: str | None = typer.Option(None, "--backend-config"),
) -> None:
    adapter = TerraformAdapter(terraform_dir)
    print(adapter.destroy_plan(out, backend_config=backend_config))


@app.command("terraform-destroy-apply")
def terraform_destroy_apply(
    terraform_dir: str = typer.Option(..., "--terraform-dir"),
    plan_file: str = typer.Option(..., "--plan-file"),
    sha256: str = typer.Option(..., "--sha256"),
    approval_token: str = typer.Option(..., "--approval-token"),
    backend_config: str | None = typer.Option(None, "--backend-config"),
    confirm: bool = typer.Option(False, "--confirm"),
) -> None:
    _require_confirmation(confirm, "Pass --confirm after reviewing the destroy plan")
    _require_mutation_flag()
    verify_approval(approval_token, f"terraform-destroy:{sha256}")
    adapter = TerraformAdapter(terraform_dir)
    print(adapter.apply_saved_plan(plan_file, sha256, backend_config=backend_config))


if __name__ == "__main__":
    app()
