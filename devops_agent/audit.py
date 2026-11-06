"""Append-only JSONL audit events with restrictive local file permissions."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def record_event(event: str, *, actor: str | None = None, details: dict[str, Any] | None = None,
                 path: str | None = None) -> None:
    target = Path(path or os.getenv("AUDIT_LOG_PATH", "./var/audit.jsonl")).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), "event": event,
             "actor": actor or os.getenv("USER", "system"), "details": details or {}}
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, sort_keys=True, default=str) + "\n")
