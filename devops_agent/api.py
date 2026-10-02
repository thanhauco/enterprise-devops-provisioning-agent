from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from .config import load_config
from .planner import build_plan
from .policy import validate_policy

app = FastAPI(title="Enterprise DevOps Provisioning Agent", version="0.1.0")


class PlanRequest(BaseModel):
    config_path: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/plan")
def create_plan(request: PlanRequest):
    try:
        cfg = load_config(request.config_path)
        errors = validate_policy(cfg)
        return {"plan": build_plan(cfg), "policy_errors": errors}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
