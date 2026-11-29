"""Terraform execution adapter. Plans are saved and applied only after fingerprint approval."""
from __future__ import annotations

import hashlib
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

from ..audit import record_event


class TerraformAdapter:
    def __init__(self, working_dir: str | Path, *, executable: str = "terraform") -> None:
        self.working_dir = Path(working_dir).expanduser().resolve()
        if not self.working_dir.is_dir():
            raise FileNotFoundError(f"Terraform directory not found: {self.working_dir}")
        self.executable = executable

    def _run(self, args: Sequence[str], *, timeout: int = 1800) -> subprocess.CompletedProcess[str]:
        command = [self.executable, *args]
        result = subprocess.run(command, cwd=self.working_dir, text=True, capture_output=True,
                                timeout=timeout, check=False,
                                env={**os.environ, "TF_IN_AUTOMATION": "1", "TF_INPUT": "0"})
        if result.returncode:
            raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}\n{result.stderr}")
        return result

    def validate(self) -> str:
        self._run(["fmt", "-check", "-recursive"])
        self._run(["init", "-backend=false", "-input=false"])
        return self._run(["validate", "-no-color"]).stdout

    def create_plan(self, output: str | Path, *, var_file: str | Path | None = None,
                    backend_config: str | Path | None = None) -> dict[str, str]:
        self._run(["fmt", "-check", "-recursive"])
        init_args = ["init", "-input=false"]
        if backend_config:
            init_args.append(f"-backend-config={Path(backend_config).resolve()}")
        self._run(init_args)
        self._run(["validate", "-no-color"])
        target = Path(output).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        args = ["plan", "-input=false", "-out", str(target)]
        if var_file:
            args.extend(["-var-file", str(Path(var_file).resolve())])
        result = self._run(args)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        record_event("terraform.plan.created", details={"sha256": digest})
        return {"plan_file": str(target), "sha256": digest, "summary": result.stdout}

    def apply_saved_plan(self, plan_file: str | Path, expected_sha256: str, *,
                         backend_config: str | Path | None = None) -> str:
        target = Path(plan_file).expanduser().resolve()
        if not target.is_file():
            raise FileNotFoundError(target)
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != expected_sha256:
            raise ValueError("Terraform saved plan hash mismatch; refusing apply")
        init_args = ["init", "-input=false"]
        if backend_config:
            init_args.append(f"-backend-config={Path(backend_config).resolve()}")
        self._run(init_args)
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected_sha256:
            raise ValueError("Terraform saved plan changed during initialization; refusing apply")
        output = self._run(["apply", "-input=false", "-auto-approve", str(target)]).stdout
        record_event("terraform.apply.completed", details={"sha256": expected_sha256})
        return output

    def destroy_plan(self, output: str | Path, *, backend_config: str | Path | None = None) -> dict[str, str]:
        target = Path(output).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        self._run(["fmt", "-check", "-recursive"])
        init_args = ["init", "-input=false"]
        if backend_config:
            init_args.append(f"-backend-config={Path(backend_config).resolve()}")
        self._run(init_args)
        result = self._run(["plan", "-destroy", "-input=false", "-out", str(target)])
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        record_event("terraform.destroy_plan.created", details={"sha256": digest})
        return {"plan_file": str(target), "sha256": digest, "summary": result.stdout}
