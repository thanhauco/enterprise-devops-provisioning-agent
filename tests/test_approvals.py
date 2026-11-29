import pytest

from devops_agent.approvals import issue_approval, verify_approval


def test_approval_token_is_bound_to_subject_and_expires(monkeypatch, tmp_path):
    monkeypatch.setenv("APPROVAL_HMAC_SECRET", "x" * 48)
    monkeypatch.setenv("APPROVAL_USED_TOKENS_PATH", str(tmp_path / "used_approvals.jsonl"))
    token = issue_approval("deploy:sample:production:sha256", ttl_seconds=60)
    with pytest.raises(ValueError, match="does not authorize"):
        verify_approval(token, "deploy:other:production:sha256")
    verified = verify_approval(token, "deploy:sample:production:sha256")
    assert verified["subject"].startswith("deploy:")
    assert verified["jti"]
    with pytest.raises(ValueError, match="already been used"):
        verify_approval(token, "deploy:sample:production:sha256")


def test_approval_requires_strong_secret(monkeypatch):
    monkeypatch.setenv("APPROVAL_HMAC_SECRET", "short")
    with pytest.raises(RuntimeError, match="32 characters"):
        issue_approval("test")
