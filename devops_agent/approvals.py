"""Signed, expiring, single-use approval records for high-impact provisioning and promotion."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]


def _secret() -> bytes:
    value = os.getenv("APPROVAL_HMAC_SECRET", "")
    if len(value) < 32:
        raise RuntimeError("APPROVAL_HMAC_SECRET must contain at least 32 characters")
    return value.encode()


def _used_tokens_path() -> Path:
    return Path(os.getenv("APPROVAL_USED_TOKENS_PATH", "./var/used_approvals.jsonl")).expanduser()


def _consume_jti(jti: str, expires: int) -> None:
    if not jti:
        raise ValueError("Approval token is missing replay-protection identifier")
    now = int(time.time())
    target = _used_tokens_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(target, os.O_RDWR | os.O_CREAT, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8") as stream:
        if fcntl is not None:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        try:
            stream.seek(0)
            active: list[dict[str, Any]] = []
            for line in stream.read().splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                if record.get("jti") == jti:
                    raise ValueError("Approval token has already been used")
                if int(record.get("expires", 0)) >= now:
                    active.append(record)
            active.append({"jti": jti, "expires": expires})
            stream.seek(0)
            stream.truncate(0)
            for record in active:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
        finally:
            if fcntl is not None:
                with suppress(OSError):
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def issue_approval(subject: str, *, ttl_seconds: int = 900, metadata: dict[str, Any] | None = None) -> str:
    if ttl_seconds < 60 or ttl_seconds > 86400:
        raise ValueError("Approval TTL must be between 60 and 86400 seconds")
    payload = {
        "jti": secrets.token_urlsafe(16),
        "subject": subject,
        "expires": int(time.time()) + ttl_seconds,
        "metadata": metadata or {},
    }
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(_secret(), body, hashlib.sha256).hexdigest().encode()
    return base64.urlsafe_b64encode(body).decode().rstrip("=") + "." + signature.decode()


def verify_approval(token: str, subject: str, *, single_use: bool = True) -> dict[str, Any]:
    try:
        encoded, supplied = token.split(".", 1)
        body = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        expected = hmac.new(_secret(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, supplied):
            raise ValueError("Approval signature is invalid")
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError("Approval payload must be a JSON object")
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError("Approval token is malformed or invalid") from exc
    if payload.get("subject") != subject:
        raise ValueError("Approval token does not authorize this operation")
    expires = int(payload.get("expires", 0))
    if expires < int(time.time()):
        raise ValueError("Approval token has expired")
    if single_use:
        _consume_jti(str(payload.get("jti", "")), expires)
    return dict(payload)
