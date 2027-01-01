from __future__ import annotations

from uuid import uuid4

from django.conf import settings
from django.db import models


class AuditEventType(models.TextChoices):
    REGISTER = "register", "Register"
    LOGIN_SUCCESS = "login_success", "Login Success"
    LOGIN_FAILED = "login_failed", "Login Failed"
    LOGIN_UNVERIFIED = "login_unverified", "Login Unverified"
    LOGOUT = "logout", "Logout"
    EMAIL_VERIFIED = "email_verified", "Email Verified"
    VERIFICATION_FAILED = "verification_failed", "Verification Failed"
    PASSWORD_RESET_REQUESTED = "password_reset_requested", "Password Reset Requested"
    PASSWORD_RESET_COMPLETED = "password_reset_completed", "Password Reset Completed"
    PASSWORD_CHANGE_REQUESTED = "password_change_requested", "Password Change Requested"
    PASSWORD_CHANGED = "password_changed", "Password Changed"
    PROFILE_UPDATED = "profile_updated", "Profile Updated"
    ACCOUNT_DELETE_REQUESTED = "account_delete_requested", "Account Delete Requested"
    ACCOUNT_DELETED = "account_deleted", "Account Deleted"
    TOKEN_REFRESH_FAILED = "token_refresh_failed", "Token Refresh Failed"
    PERMISSION_DENIED = "permission_denied", "Permission Denied"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded", "Rate Limit Exceeded"
    XSS_DETECTED = "xss_detected", "XSS Detected"
    SUPERUSER_CREATED = "superuser_created", "Superuser Created"


class AuditOutcome(models.TextChoices):
    SUCCESS = "success", "Success"
    FAILURE = "failure", "Failure"
    WARNING = "warning", "Warning"


class AuditLog(models.Model):
    """Immutable audit log for authentication and security events."""

    id = models.UUIDField(primary_key=True, editable=False, default=uuid4)
    event_type = models.CharField(
        max_length=64,
        choices=AuditEventType.choices,
        db_index=True,
    )
    outcome = models.CharField(
        max_length=16,
        choices=AuditOutcome.choices,
        default=AuditOutcome.SUCCESS,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    actor_email_masked = models.CharField(max_length=120, blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    path = models.CharField(max_length=255, blank=True, default="")
    metadata: models.JSONField[dict[str, Any]] = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event_type", "-created_at"]),
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["ip_address", "-created_at"]),
        ]

    def __str__(self) -> str:
        actor = self.actor_email_masked or "anonymous"
        return f"{self.event_type} ({self.outcome}) - {actor}"
