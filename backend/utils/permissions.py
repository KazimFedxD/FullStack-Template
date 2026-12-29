from __future__ import annotations

import hmac
import logging
import os
from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from utils.sanitizer import mask_email

security_logger = logging.getLogger("security")


def _log_permission_denied(permission_name: str, request: Request, reason: str = "") -> None:
    from backend.middleware import get_client_ip

    user = getattr(request, "user", None)
    is_auth = bool(user is not None and getattr(user, "is_authenticated", False))
    user_label = mask_email(getattr(user, "email", "")) if is_auth else "Anonymous"
    user_id = str(getattr(user, "id", "")) if is_auth and getattr(user, "id", None) else None
    ip = get_client_ip(request)
    method = getattr(request, "method", "UNKNOWN")
    path = getattr(request, "path", "")

    security_logger.warning(
        "Permission denied (%s) for %s on %s %s from %s%s",
        permission_name,
        user_label,
        method,
        path,
        ip,
        f" ({reason})" if reason else "",
        extra={
            "permission": permission_name,
            "user": user_label,
            "user_id": user_id,
            "method": method,
            "path": path,
            "ip": ip,
        },
    )

    try:
        from admin.services import AuditEventType, AuditOutcome, record_audit_event

        record_audit_event(
            AuditEventType.PERMISSION_DENIED,
            outcome=AuditOutcome.FAILURE,
            user=user if is_auth else None,
            request=request,
            path=path,
            metadata={
                "permission": permission_name,
                "method": method,
                **({"reason": reason} if reason else {}),
            },
        )
    except Exception:
        pass


class IsStaff(BasePermission):
    """
    Custom permission to only allow staff members to access certain views.
    """

    def has_permission(self, request: Request, view: Any) -> bool:
        allowed = bool(request.user.is_authenticated and request.user.is_staff)
        if not allowed:
            _log_permission_denied("IsStaff", request)
        return allowed


class IsAdmin(BasePermission):
    """
    Custom permission to only allow admin users to access certain views.
    """

    def has_permission(self, request: Request, view: Any) -> bool:
        allowed = bool(request.user.is_authenticated and request.user.is_superuser)
        if not allowed:
            _log_permission_denied("IsAdmin", request)
        return allowed

class IsStaffOrAdmin(BasePermission):
    """
    Custom permission to allow access to staff or admin users.
    """

    def has_permission(self, request: Request, view: Any) -> bool:
        allowed = bool(request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser))
        if not allowed:
            _log_permission_denied("IsStaffOrAdmin", request)
        return allowed


class APIKeyPermission(BasePermission):
    """
    Custom permission to allow access only if a valid API key is provided in the headers.
    Set API_KEY in environment variables to use this permission.
    """

    def has_permission(self, request: Request, view: Any) -> bool:
        valid_api_key = os.getenv("API_KEY")
        if not valid_api_key:
            security_logger.error(
                "APIKeyPermission rejected request on %s %s: API_KEY is not configured",
                getattr(request, "method", "UNKNOWN"),
                getattr(request, "path", ""),
            )
            _log_permission_denied("APIKeyPermission", request, reason="api_key_not_configured")
            return False

        api_key = request.headers.get("X-API-KEY")
        if not api_key or not hmac.compare_digest(api_key, valid_api_key):
            _log_permission_denied("APIKeyPermission", request, reason="invalid_api_key")
            return False

        return True
