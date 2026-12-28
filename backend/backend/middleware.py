from __future__ import annotations

import logging
import time
from typing import Any

from django.utils.deprecation import MiddlewareMixin

from utils.sanitizer import mask_email

logger = logging.getLogger("api.requests")

# Routine crawler, static, and auth-polling paths whose 2xx/3xx responses
# do not need INFO log entries. 4xx/5xx responses on these paths are still logged.
SILENT_SUCCESS_PATHS: frozenset[str] = frozenset(
    {
        "/favicon.ico",
        "/robots.txt",
        "/sitemap.xml",
        "/api/robots.txt",
        "/api/sitemap.xml",
        "/api/auth/user/authenticated/",
    }
)

SILENT_SUCCESS_PREFIXES: tuple[str, ...] = ("/static/",)


def get_client_ip(request: Any) -> str:
    """Extract the real client IP address from request headers or socket metadata."""
    if request is None:
        return "unknown"

    meta = getattr(request, "META", {}) or {}
    x_forwarded_for = meta.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        first_ip = x_forwarded_for.split(",")[0].strip()
        if first_ip:
            return first_ip

    x_real_ip = meta.get("HTTP_X_REAL_IP")
    if x_real_ip:
        return x_real_ip.strip()

    return meta.get("REMOTE_ADDR", "unknown")


def _extract_user_context(request: Any) -> tuple[str, str | None]:
    """Return (masked_user_label, user_id_or_none) without exposing raw PII."""
    user = getattr(request, "user", None)
    if user is not None and getattr(user, "is_authenticated", False):
        email = getattr(user, "email", "") or ""
        masked = mask_email(email) if email else f"user:{getattr(user, 'id', 'unknown')}"
        user_id = getattr(user, "id", None)
        return masked, str(user_id) if user_id is not None else None
    return "Anonymous", None


def _is_silent_success_path(path: str) -> bool:
    return path in SILENT_SUCCESS_PATHS or path.startswith(SILENT_SUCCESS_PREFIXES)


class RequestLoggingMiddleware(MiddlewareMixin):
    """Log HTTP requests with timing, masked user info, and structured fields."""

    def process_request(self, request: Any):
        """Mark the start time of the request."""
        request.start_time = time.monotonic()
        return None

    def process_response(self, request: Any, response: Any):
        """Log request details after response is generated."""
        status_code = getattr(response, "status_code", 200)
        path = getattr(request, "path", "")

        if status_code < 400 and _is_silent_success_path(path):
            return response

        start_time = getattr(request, "start_time", None)
        duration_ms = round((time.monotonic() - start_time) * 1000, 2) if start_time is not None else None

        user_label, user_id = _extract_user_context(request)
        request_data = {
            "method": getattr(request, "method", "UNKNOWN"),
            "path": path,
            "user": user_label,
            "user_id": user_id,
            "ip": get_client_ip(request),
            "user_agent": (getattr(request, "META", {}) or {}).get("HTTP_USER_AGENT", "")[:200],
            "status_code": status_code,
            "duration_ms": duration_ms,
        }

        summary = (
            f"{request_data['method']} {path} -> {status_code}"
            f"{f' ({duration_ms}ms)' if duration_ms is not None else ''}"
            f" [user={user_label} ip={request_data['ip']}]"
        )

        if status_code >= 500:
            logger.error(summary, extra=request_data)
        elif status_code >= 400:
            logger.warning(summary, extra=request_data)
        else:
            logger.info(summary, extra=request_data)

        return response

    def process_exception(self, request: Any, exception: Exception):
        """Log unhandled exceptions raised during request processing."""
        user_label, user_id = _extract_user_context(request)
        logger.exception(
            "Unhandled exception in %s %s: %s",
            getattr(request, "method", "UNKNOWN"),
            getattr(request, "path", ""),
            exception,
            extra={
                "method": getattr(request, "method", "UNKNOWN"),
                "path": getattr(request, "path", ""),
                "user": user_label,
                "user_id": user_id,
                "ip": get_client_ip(request),
            },
        )
        return None

    def get_client_ip(self, request: Any) -> str:
        """Backwards-compatible instance method delegating to module helper."""
        return get_client_ip(request)
