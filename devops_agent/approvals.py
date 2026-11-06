"""Signed, expiring approval records for high-impact provisioning and production promotion."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from typing import Any


def _secret() -> bytes:
    value = os.getenv("APPROVAL_HMAC_SECRET", "")
    if len(value) < 32:
        raise RuntimeError("APPROVAL_HMAC_SECRET must contain at least 32 characters")
    return value.encode()


def issue_approval(subject: str, *, ttl_seconds: int = 900, metadata: dict[str, Any] | None = None) -> str:
    if ttl_seconds < 60 or ttl_seconds > 86400:
        raise ValueError("Approval TTL must be between 60 and 86400 seconds")
    payload = {"subject": subject, "expires": int(time.time()) + ttl_seconds, "metadata": metadata or {}}
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(_secret(), body, hashlib.sha256).hexdigest().encode()
    import base64
    return base64.urlsafe_b64encode(body).decode().rstrip("=") + "." + signature.decode()


def verify_approval(token: str, subject: str) -> dict[str, Any]:
    import base64
    try:
        encoded, supplied = token.split(".", 1)
        body = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        expected = hmac.new(_secret(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, supplied):
            raise ValueError("Approval signature is invalid")
        payload = json.loads(body)
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError("Approval token is malformed or invalid") from exc
    if payload.get("subject") != subject:
        raise ValueError("Approval token does not authorize this operation")
    if int(payload.get("expires", 0)) < int(time.time()):
        raise ValueError("Approval token has expired")
    return payload
