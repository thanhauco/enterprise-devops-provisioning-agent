import json
from pathlib import Path

import typer
from rich import print

from .config import load_config
from .orchestrator import apply_plan
from .planner import build_plan
from .policy import validate_policy

app = typer.Typer(help="Enterprise GitHub + Azure provisioning agent")


@app.command()
def plan(config: str = typer.Option(..., "--config"), out: str = typer.Option("plan.json", "--out")) -> None:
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
def apply(
    config: str = typer.Option(..., "--config"),
    plan_file: str = typer.Option(..., "--plan"),
    confirm: bool = typer.Option(False, "--confirm"),
) -> None:
    if not confirm:
        raise typer.BadParameter("Pass --confirm after reviewing the plan")
    cfg = load_config(config)
    print(apply_plan(cfg, plan_file))


if __name__ == "__main__":
    app()
