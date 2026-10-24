from copy import deepcopy
from devops_agent.policy import validate_policy


def test_example_configuration_has_expected_policy_errors(config):
    errors = validate_policy(config)
    assert any("tenant_id" in error for error in errors)
    assert any("subscription_id" in error for error in errors)
    assert any("manual" in error for error in errors)


def test_production_requires_reviewer(config):
    cfg = deepcopy(config)
    production = next(env for env in cfg.github.environments if env.name == "production")
    production.required_reviewers = []
    assert "Production environment requires at least one reviewer" in validate_policy(cfg)


def test_private_same_digest_policy_is_retained(config):
    cfg = deepcopy(config)
    cfg.deployment.promote_same_digest = False
    assert "Promotion must use the same immutable artifact digest" in validate_policy(cfg)
