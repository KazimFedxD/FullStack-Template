from __future__ import annotations

import ipaddress
import logging
from typing import Any

from backend.middleware import get_client_ip
from utils.sanitizer import mask_email

from .models import AuditEventType, AuditLog, AuditOutcome

logger = logging.getLogger("admin")


def _normalize_ip(raw_ip: str | None) -> str | None:
    if not raw_ip:
        return None
    candidate = raw_ip.strip()
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def record_audit_event(
    event_type: str,
    *,
    outcome: str = AuditOutcome.SUCCESS,
    user: Any = None,
    email: str | None = None,
    request: Any = None,
    path: str = "",
    metadata: dict[str, Any] | None = None,
) -> AuditLog | None:
    """Persist an authentication or security event to admin.AuditLog.

    Fail-safe: database issues are logged via the ``admin`` logger (which writes
    to ``errors.log``) so audit persistence failures never break user requests.
    """
    try:
        resolved_user = user
        if resolved_user is None and request is not None:
            req_user = getattr(request, "user", None)
            if req_user is not None and getattr(req_user, "is_authenticated", False):
                resolved_user = req_user

        if resolved_user is not None and not getattr(resolved_user, "is_authenticated", True):
            resolved_user = None
        if resolved_user is not None and getattr(resolved_user, "pk", None) is None:
            resolved_user = None

        raw_email = email
        if not raw_email and resolved_user is not None:
            raw_email = getattr(resolved_user, "email", "") or ""
        masked = mask_email(raw_email) if raw_email else ""

        ip_addr = _normalize_ip(get_client_ip(request)) if request is not None else None
        meta = getattr(request, "META", {}) or {} if request is not None else {}
        user_agent = str(meta.get("HTTP_USER_AGENT", ""))[:255]
        resolved_path = (path or (getattr(request, "path", "") if request is not None else ""))[:255]

        return AuditLog.objects.create(
            event_type=event_type,
            outcome=outcome,
            user=resolved_user,
            actor_email_masked=masked[:120],
            ip_address=ip_addr,
            user_agent=user_agent,
            path=resolved_path,
            metadata=metadata or {},
        )
    except Exception:
        logger.exception("Failed to record AuditLog entry for event_type=%s", event_type)
        return None


__all__ = [
    "AuditEventType",
    "AuditLog",
    "AuditOutcome",
    "record_audit_event",
]
