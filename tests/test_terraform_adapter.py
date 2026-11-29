import hashlib
import subprocess

import pytest

from devops_agent.adapters.terraform import TerraformAdapter


def test_saved_plan_hash_is_verified_before_apply(tmp_path, monkeypatch):
    work = tmp_path / "tf"
    work.mkdir()
    plan = tmp_path / "saved.tfplan"
    plan.write_bytes(b"plan-binary")
    adapter = TerraformAdapter(work)
    with pytest.raises(ValueError, match="hash mismatch"):
        adapter.apply_saved_plan(plan, "0" * 64)
    calls = []
    def fake_run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="applied", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    digest = hashlib.sha256(plan.read_bytes()).hexdigest()
    assert adapter.apply_saved_plan(plan, digest) == "applied"
    assert calls[-1][0:2] == ["terraform", "apply"]
