"""LangGraph-based intake graph. LLM is an advisory parser; policy remains deterministic."""
from __future__ import annotations

from typing import Any, TypedDict, cast

from .models import ProvisioningConfig
from .planner import build_plan
from .policy import validate_policy


class IntakeState(TypedDict, total=False):
    requirements: str
    interpretation: dict[str, Any]
    plan: dict[str, Any]
    policy_errors: list[str]
    status: str


def run_intake(config: ProvisioningConfig, requirements: str, *, use_llm: bool = False) -> IntakeState:
    """Execute a small LangGraph when available; use the same deterministic nodes otherwise."""
    def interpret(state: IntakeState) -> IntakeState:
        if not use_llm:
            return {"interpretation": {"summary": state["requirements"],
                    "note": "LLM disabled; requirements retained as untrusted text."}}
        from .llm import AzureOpenAIPlanner
        return {"interpretation": AzureOpenAIPlanner().interpret(state["requirements"])}

    def validate(_: IntakeState) -> IntakeState:
        return {"policy_errors": validate_policy(config)}

    def plan(_: IntakeState) -> IntakeState:
        return {"plan": build_plan(config)}

    def finish(state: IntakeState) -> IntakeState:
        return {"status": "ready_for_review" if not state.get("policy_errors") else "blocked_by_policy"}

    try:
        from langgraph.graph import END, START, StateGraph
        graph = StateGraph(IntakeState)
        graph.add_node("interpret", interpret)
        graph.add_node("policy", validate)  # type: ignore[arg-type]
        graph.add_node("plan", plan)  # type: ignore[arg-type]
        graph.add_node("finish", finish)
        graph.add_edge(START, "interpret")
        graph.add_edge("interpret", "policy")
        graph.add_edge("policy", "plan")
        graph.add_edge("plan", "finish")
        graph.add_edge("finish", END)
        return cast(IntakeState, graph.compile().invoke({"requirements": requirements}))
    except ImportError:
        state: IntakeState = {"requirements": requirements}
        for node in (interpret, validate, plan, finish):
            state.update(node(state))
        return state
