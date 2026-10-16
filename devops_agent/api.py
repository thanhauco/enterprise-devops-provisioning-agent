from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .config import load_config
from .planner import build_plan
from .policy import validate_policy

app = FastAPI(title="Enterprise DevOps Provisioning Agent", version="0.2.0")


class PlanRequest(BaseModel):
    config_path: str = Field(min_length=1, max_length=4096)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/plan")
def create_plan(request: PlanRequest) -> dict:
    try:
        cfg = load_config(request.config_path)
        errors = validate_policy(cfg)
        return {"plan": build_plan(cfg), "policy_errors": errors, "valid": not errors}
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
