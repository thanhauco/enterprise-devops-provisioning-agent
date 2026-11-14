"""Minimal production-ready FastAPI service health endpoints."""
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="AI Platform API", version="1.0.0")


class Readiness(BaseModel):
    status: str
    service: str


@app.get("/health/live", response_model=Readiness, tags=["health"])
def liveness() -> Readiness:
    return Readiness(status="ok", service="ai-platform")


@app.get("/health/ready", response_model=Readiness, tags=["health"])
def readiness() -> Readiness:
    # Add dependency checks (database, vector store, model endpoint) here.
    return Readiness(status="ready", service="ai-platform")
