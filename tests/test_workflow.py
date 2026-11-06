from devops_agent.workflow import run_intake


def test_intake_returns_plan_and_policy(config):
    result = run_intake(config, "Build a Python AI API")
    assert result["plan"]["repository"] == f"{config.github.owner}/{config.github.repository}"
    assert result["status"] == "blocked_by_policy"
    assert result["interpretation"]["note"].startswith("LLM disabled")
