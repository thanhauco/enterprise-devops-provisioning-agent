def test_plan_contains_required_environments(config):
    from devops_agent.planner import build_plan
    plan = build_plan(config)
    environments = [a["name"] for a in plan["actions"] if a["type"] == "github.configure_environment"]
    assert environments == ["dev", "qa", "staging", "production"]


def test_plan_fingerprint_is_stable_for_same_configuration(config):
    from devops_agent.planner import build_plan
    assert build_plan(config)["plan_id"] == build_plan(config)["plan_id"]


def test_plan_fingerprint_covers_all_configuration_fields(config):
    from copy import deepcopy

    from devops_agent.planner import build_plan
    changed = deepcopy(config)
    changed.project.description += " updated"
    assert build_plan(config)["plan_id"] != build_plan(changed)["plan_id"]
