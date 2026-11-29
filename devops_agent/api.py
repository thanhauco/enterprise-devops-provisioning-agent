from __future__ import annotations

import hmac
import logging
import os
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .audit import record_event
from .config import load_config
from .deployment import deploy, rollback
from .orchestrator import apply_plan
from .planner import build_plan
from .policy import validate_policy
from .workflow import run_intake


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    from .telemetry import configure_telemetry
    configure_telemetry()
    yield


app = FastAPI(title="Enterprise DevOps Provisioning Agent", version="1.0.0", lifespan=lifespan)
logger = logging.getLogger("devops_agent.api")


@app.middleware("http")
async def correlation_and_audit(request: Request,
                                call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    correlation_id = request.headers.get("x-correlation-id", str(uuid.uuid4()))
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["x-correlation-id"] = correlation_id
    logger.info("http_request", extra={"correlation_id": correlation_id,
                "method": request.method, "path": request.url.path, "status_code": response.status_code})
    return response


class PlanRequest(BaseModel):
    config_path: str = Field(min_length=1, max_length=4096)


class IntakeRequest(PlanRequest):
    requirements: str = Field(min_length=1, max_length=30000)
    use_llm: bool = False


class ApplyRequest(PlanRequest):
    plan_path: str = Field(min_length=1, max_length=4096)
    approval_token: str | None = None


class DeployRequest(PlanRequest):
    environment: str
    digest: str
    approval_token: str | None = None


class RollbackRequest(PlanRequest):
    environment: str
    approval_token: str | None = None


def _resolve_scoped_path(raw_path: str, *, env_var: str) -> str:
    base_root = Path(os.getenv(env_var) or Path.cwd()).expanduser().resolve()
    candidate = Path(raw_path).expanduser()
    resolved = candidate.resolve() if candidate.is_absolute() else (base_root / candidate).resolve()
    if not resolved.is_relative_to(base_root):
        raise PermissionError(f"Path must resolve inside {env_var}")
    return str(resolved)


def _handle_api_error(exc: Exception, http_request: Request, action: str) -> HTTPException:
    correlation_id = getattr(http_request.state, "correlation_id", "")
    logger.warning(
        "api_error",
        extra={"action": action, "correlation_id": correlation_id, "error_type": type(exc).__name__},
        exc_info=exc,
    )
    if isinstance(exc, PermissionError):
        return HTTPException(
            status_code=403,
            detail=f"Operation not permitted (correlation_id={correlation_id})",
        )
    if isinstance(exc, (FileNotFoundError, ValueError)):
        return HTTPException(
            status_code=400,
            detail=f"Invalid request or configuration (correlation_id={correlation_id})",
        )
    return HTTPException(
        status_code=400,
        detail=f"Operation failed (correlation_id={correlation_id})",
    )


def require_api_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("API_BEARER_TOKEN", "")
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="API_BEARER_TOKEN must be configured (32+ chars)")
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    if not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="Invalid bearer token")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/plan", dependencies=[Depends(require_api_token)])
def create_plan(request: PlanRequest, http_request: Request) -> dict[str, Any]:
    try:
        config_path = _resolve_scoped_path(request.config_path, env_var="AGENT_CONFIG_ROOT")
        cfg = load_config(config_path)
        errors = validate_policy(cfg)
        result = build_plan(cfg)
        return {"plan": result, "policy_errors": errors, "valid": not errors}
    except (OSError, ValueError, PermissionError) as exc:
        raise _handle_api_error(exc, http_request, "plan") from exc


@app.post("/intake", dependencies=[Depends(require_api_token)])
def intake(request: IntakeRequest, http_request: Request) -> dict[str, Any]:
    try:
        config_path = _resolve_scoped_path(request.config_path, env_var="AGENT_CONFIG_ROOT")
        cfg = load_config(config_path)
        return dict(run_intake(cfg, request.requirements, use_llm=request.use_llm))
    except (OSError, ValueError, PermissionError, RuntimeError) as exc:
        raise _handle_api_error(exc, http_request, "intake") from exc


@app.post("/apply", dependencies=[Depends(require_api_token)])
def apply(request: ApplyRequest, http_request: Request) -> dict[str, Any]:
    try:
        config_path = _resolve_scoped_path(request.config_path, env_var="AGENT_CONFIG_ROOT")
        plan_path = _resolve_scoped_path(request.plan_path, env_var="AGENT_ARTIFACT_ROOT")
        result = apply_plan(load_config(config_path), plan_path,
                            approval_token=request.approval_token)
        record_event("api.apply", actor="api", details={
            "correlation_id": http_request.state.correlation_id,
            "repository": result.get("repository_url"),
        })
        return result
    except (OSError, ValueError, PermissionError, RuntimeError) as exc:
        raise _handle_api_error(exc, http_request, "apply") from exc


@app.post("/deploy", dependencies=[Depends(require_api_token)])
def deploy_environment(request: DeployRequest, http_request: Request) -> dict[str, Any]:
    try:
        config_path = _resolve_scoped_path(request.config_path, env_var="AGENT_CONFIG_ROOT")
        result = deploy(load_config(config_path), request.environment, request.digest,
                        approval_token=request.approval_token)
        record_event("api.deploy", actor="api", details={
            "correlation_id": http_request.state.correlation_id,
            "environment": request.environment,
            "digest": request.digest,
        })
        return result
    except (OSError, ValueError, PermissionError, RuntimeError) as exc:
        raise _handle_api_error(exc, http_request, "deploy") from exc


@app.post("/rollback", dependencies=[Depends(require_api_token)])
def rollback_environment(request: RollbackRequest, http_request: Request) -> dict[str, Any]:
    try:
        config_path = _resolve_scoped_path(request.config_path, env_var="AGENT_CONFIG_ROOT")
        result = rollback(load_config(config_path), request.environment,
                          approval_token=request.approval_token)
        record_event("api.rollback", actor="api", details={
            "correlation_id": http_request.state.correlation_id,
            "environment": request.environment,
            "digest": result.get("digest"),
        })
        return result
    except (OSError, ValueError, PermissionError, RuntimeError) as exc:
        raise _handle_api_error(exc, http_request, "rollback") from exc
