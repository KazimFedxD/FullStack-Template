from __future__ import annotations

import logging
import os
from urllib.parse import quote

from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django_ratelimit.decorators import ratelimit
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework_simplejwt.tokens import RefreshToken

from admin.services import AuditEventType, AuditOutcome, record_audit_event
from utils.error_handler import ErrorType, error_response, handle_exception, success_response
from utils.mail import get_template, sendmail
from utils.sanitizer import mask_email

from .models import AuthAcc, VerificationToken, authenticate
from .serializers import (
    AuthAccSerializer,
    AuthProfileSerializer,
    DeleteAccountSerializer,
    PasswordChangeConfirmSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    VerificationRequestSerializer,
)
from .services import issue_verification_token, revoke_user_sessions, serialize_user

logger = logging.getLogger("usermanagement")
security_logger = logging.getLogger("security")

APP_NAME = os.getenv("APP_NAME", "Template")
BASE_URL = os.getenv("BASE_URL", "http://localhost").rstrip("/")
FRONTEND_URL = os.getenv("FRONTEND_URL", BASE_URL).rstrip("/")

VERIFICATION_COPY = {
    "email_verification": {
        "title": "Email Verification",
        "button_label": "Verify Email",
        "intro": "Please verify your email address using the code below.",
        "security_note": "This code expires in 10 minutes.",
    },
    "password_reset": {
        "title": "Password Reset Verification",
        "button_label": "Continue Reset",
        "intro": "Use the code below to continue resetting your password.",
        "security_note": "This password reset code expires in 10 minutes.",
    },
    "password_change": {
        "title": "Password Change Verification",
        "button_label": "Continue Change",
        "intro": "Use the code below to confirm your password change.",
        "security_note": "This password change code expires in 10 minutes.",
    },
    "account_delete": {
        "title": "Account Deletion Verification",
        "button_label": "Confirm Deletion",
        "intro": "Use the code below to confirm deletion of your account.",
        "security_note": "This deletion code expires in 10 minutes.",
    },
}


def _build_verification_url(email: str, reason: str, code: str) -> str:
    return (
        f"{FRONTEND_URL}/verify?email={quote(email)}"
        f"&reason={quote(reason)}&code={quote(code)}"
    )


def _send_verification_email(user: AuthAcc, reason: str) -> str:
    details = VERIFICATION_COPY[reason]
    token = issue_verification_token(user, reason)
    verification_url = _build_verification_url(user.email, reason, token)

    mail_template = get_template(
        "verify_email",
        app_name=APP_NAME,
        email=user.email,
        code=token,
        base_url=FRONTEND_URL,
        title=details["title"],
        intro=details["intro"],
        button_label=details["button_label"],
        button_url=verification_url,
        security_note=details["security_note"],
        masked_email=mask_email(user.email),
    )

    sent = sendmail(user.email, f"{APP_NAME} {details['title']}", mail_template)
    if not sent:
        raise ValueError(f"Unable to send {details['title'].lower()} email")

    logger.info(
        "Verification email sent to %s (ID: %s) reason=%s",
        mask_email(user.email),
        user.id,
        reason,
    )
    return token


def _verify_code(user: AuthAcc, code: str, reason: str) -> bool:
    """Validate a verification code without letting missing/expired tokens bubble as 500s."""
    try:
        return bool(VerificationToken.check(user, code, reason))
    except ValueError:
        return False


def _auth_response(user: AuthAcc, message: str, status_code: int = status.HTTP_200_OK):
    return success_response(
        message,
        data=serialize_user(user),
        status_code=status_code,
    )


def _clear_auth_cookies(response):
    response.delete_cookie("refresh_token", path="/")
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("csrftoken", path="/")
    return response


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["register"], method="POST")
def register(request: Request):
    """Register a new user and send an email verification code."""
    try:
        if request.user.is_authenticated:
            security_logger.warning(
                "Registration attempt by already authenticated user: %s (ID: %s)",
                mask_email(request.user.email),
                request.user.id,
            )
            return error_response(
                ErrorType.BAD_REQUEST,
                "You are already logged in",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        serializer = AuthAccSerializer(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Registration validation failed for %s: %s",
                mask_email(request.data.get("email", "")),
                serializer.errors,
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Registration validation failed",
                details={"validation_errors": serializer.errors},
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        user = serializer.create(serializer.validated_data)
        _send_verification_email(user, "email_verification")

        logger.info("User registered successfully: %s (ID: %s)", mask_email(user.email), user.id)
        record_audit_event(
            AuditEventType.REGISTER,
            outcome=AuditOutcome.SUCCESS,
            user=user,
            email=user.email,
            request=request,
        )
        return success_response(
            "Registration successful. Check your email for the verification code.",
            data={
                "user": serialize_user(user),
                "verification_required": True,
            },
            status_code=status.HTTP_201_CREATED,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            "User registration",
            "Failed to register user. Please try again.",
        )


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["login"], method="POST")
def login(request: Request):
    """Login a user and set cookie-based JWT tokens."""
    try:
        email = request.data.get("email")
        password = request.data.get("password")

        if request.user.is_authenticated:
            security_logger.warning(
                "Login attempt by already authenticated user: %s (ID: %s)",
                mask_email(request.user.email),
                request.user.id,
            )
            return error_response(
                ErrorType.BAD_REQUEST,
                "You are already logged in",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        if not email or not password:
            security_logger.warning(
                "Login attempt with missing credentials for %s",
                mask_email(email or ""),
            )
            record_audit_event(
                AuditEventType.LOGIN_FAILED,
                outcome=AuditOutcome.FAILURE,
                email=email or "",
                request=request,
                metadata={"reason": "missing_credentials"},
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Email and password are required",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        try:
            user = authenticate(email=email, password=password)
        except ValueError:
            user = AuthAcc.objects.filter(email=email).first()
            if not user:
                security_logger.warning(
                    "Failed login attempt for %s (invalid credentials)",
                    mask_email(email),
                )
                record_audit_event(
                    AuditEventType.LOGIN_FAILED,
                    outcome=AuditOutcome.FAILURE,
                    email=email,
                    request=request,
                    metadata={"reason": "invalid_credentials"},
                )
                return error_response(
                    ErrorType.AUTHENTICATION_ERROR,
                    "Invalid credentials",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    log_error=False,
                )

            security_logger.warning(
                "Unverified user login attempt: %s (ID: %s)",
                mask_email(user.email),
                user.id,
            )
            _send_verification_email(user, "email_verification")
            record_audit_event(
                AuditEventType.LOGIN_UNVERIFIED,
                outcome=AuditOutcome.WARNING,
                user=user,
                email=user.email,
                request=request,
            )
            return success_response(
                "Your account is not verified yet. We sent a new verification code.",
                data={"verification_required": True, "user": serialize_user(user)},
                status_code=status.HTTP_202_ACCEPTED,
            )

        if not user:
            security_logger.warning(
                "Failed login attempt for %s (invalid credentials)",
                mask_email(email),
            )
            record_audit_event(
                AuditEventType.LOGIN_FAILED,
                outcome=AuditOutcome.FAILURE,
                email=email,
                request=request,
                metadata={"reason": "invalid_credentials"},
            )
            return error_response(
                ErrorType.AUTHENTICATION_ERROR,
                "Invalid credentials",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        user.set_last_login()
        refresh = RefreshToken.for_user(user)
        response = _auth_response(user, "Login successful")
        response.set_cookie(
            "refresh_token",
            str(refresh),
            max_age=60 * 60 * 24 * 7,
            httponly=True,
            secure=not settings.DEBUG,
            samesite="Lax",
        )
        response.set_cookie(
            "access_token",
            str(refresh.access_token),
            max_age=60 * 5,
            httponly=True,
            secure=not settings.DEBUG,
            samesite="Lax",
        )

        logger.info("User logged in successfully: %s (ID: %s)", mask_email(user.email), user.id)
        record_audit_event(
            AuditEventType.LOGIN_SUCCESS,
            outcome=AuditOutcome.SUCCESS,
            user=user,
            email=user.email,
            request=request,
        )
        return response
    except Exception as exc:
        return handle_exception(exc, "User login", "Failed to log in. Please try again.")


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["resend_verification"], method="POST")
def resend_verification(request: Request):
    """Resend email verification code for an existing unverified account."""
    try:
        serializer = VerificationRequestSerializer(data=request.data)
        if not serializer.is_valid():
            logger.warning("Resend verification validation failed: %s", serializer.errors)
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Email is required",
                details={"validation_errors": serializer.errors},
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        email = serializer.validated_data["email"]
        user = AuthAcc.objects.filter(email=email).first()
        if user and not user.verified:
            _send_verification_email(user, "email_verification")
        else:
            logger.debug(
                "Resend verification no-op for %s (exists=%s verified=%s)",
                mask_email(email),
                bool(user),
                bool(user and user.verified),
            )

        return success_response(
            "If an account exists for that email, a verification code has been sent.",
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            "Resend verification",
            "Failed to resend the verification code.",
        )


@api_view(["GET"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["verify_email"], method="GET")
def verify(request: Request):
    """Verify the user's email using the verification token."""
    try:
        email = request.query_params.get("email")
        token = request.query_params.get("code")
        reason = request.query_params.get("reason", "email_verification")

        if reason not in VERIFICATION_COPY:
            security_logger.warning("Unsupported verification flow requested: reason=%s", reason)
            record_audit_event(
                AuditEventType.VERIFICATION_FAILED,
                outcome=AuditOutcome.FAILURE,
                email=email or "",
                request=request,
                metadata={"reason": "unsupported_flow", "requested_reason": reason},
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Unsupported verification flow.",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        if not email or not token:
            security_logger.warning(
                "Email verification missing parameters for %s",
                mask_email(email or ""),
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Email and verification code are required",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        user = AuthAcc.objects.filter(email=email).first()
        if not user:
            security_logger.warning(
                "Email verification attempted for unknown account: %s",
                mask_email(email),
            )
            record_audit_event(
                AuditEventType.VERIFICATION_FAILED,
                outcome=AuditOutcome.FAILURE,
                email=email,
                request=request,
                metadata={"reason": "user_not_found"},
            )
            return error_response(
                ErrorType.NOT_FOUND,
                "User not found",
                status_code=status.HTTP_404_NOT_FOUND,
                log_error=False,
            )

        if reason != "email_verification":
            security_logger.warning(
                "Email verification called with non-email reason=%s for %s (ID: %s)",
                reason,
                mask_email(user.email),
                user.id,
            )
            return error_response(
                ErrorType.BAD_REQUEST,
                "Use the password or delete workflow pages for this verification code.",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        if user.verified:
            return success_response(
                "Your email is already verified.",
                data={"verified": True, "user": serialize_user(user)},
                status_code=status.HTTP_200_OK,
            )

        if not _verify_code(user, token, "email_verification"):
            security_logger.warning(
                "Invalid or expired email verification code for %s (ID: %s)",
                mask_email(user.email),
                user.id,
            )
            record_audit_event(
                AuditEventType.VERIFICATION_FAILED,
                outcome=AuditOutcome.FAILURE,
                user=user,
                email=user.email,
                request=request,
                metadata={"reason": "invalid_or_expired_code", "flow": "email_verification"},
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Invalid or expired verification code",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        user.verified = True
        user.save(update_fields=["verified"])
        logger.info("Email verified successfully for %s (ID: %s)", mask_email(user.email), user.id)
        record_audit_event(
            AuditEventType.EMAIL_VERIFIED,
            outcome=AuditOutcome.SUCCESS,
            user=user,
            email=user.email,
            request=request,
        )
        return success_response(
            "Email verified successfully",
            data={"verified": True, "user": serialize_user(user)},
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(exc, "Email verification", "Failed to verify email. Please try again.")


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["request_password_reset"], method="POST")
def request_password_reset(request: Request):
    """Send a password reset verification code to the provided email."""
    try:
        serializer = PasswordResetRequestSerializer(data=request.data)
        if not serializer.is_valid():
            logger.warning("Password reset request validation failed: %s", serializer.errors)
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Email is required",
                details={"validation_errors": serializer.errors},
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        email = serializer.validated_data["email"]
        user = AuthAcc.objects.filter(email=email).first()
        if user:
            _send_verification_email(user, "password_reset")
            record_audit_event(
                AuditEventType.PASSWORD_RESET_REQUESTED,
                outcome=AuditOutcome.SUCCESS,
                user=user,
                email=user.email,
                request=request,
            )
        else:
            logger.debug("Password reset request no-op for unknown email: %s", mask_email(email))

        return success_response(
            "If the account exists, we sent a password reset code.",
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            "Password reset request",
            "Failed to request a password reset code.",
        )


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["reset_password"], method="POST")
def reset_password(request: Request):
    """Reset a password using a verification code and a new password."""
    try:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Password reset validation failed for %s: %s",
                mask_email(request.data.get("email", "")),
                serializer.errors,
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Password reset validation failed",
                details={"validation_errors": serializer.errors},
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        email = serializer.validated_data["email"]
        code = serializer.validated_data["code"]
        new_password = serializer.validated_data["new_password"]
        user = AuthAcc.objects.filter(email=email).first()
        if not user:
            security_logger.warning(
                "Password reset attempted for unknown account: %s",
                mask_email(email),
            )
            record_audit_event(
                AuditEventType.VERIFICATION_FAILED,
                outcome=AuditOutcome.FAILURE,
                email=email,
                request=request,
                metadata={"reason": "user_not_found", "flow": "password_reset"},
            )
            return error_response(
                ErrorType.NOT_FOUND,
                "User not found",
                status_code=status.HTTP_404_NOT_FOUND,
                log_error=False,
            )

        if not _verify_code(user, code, "password_reset"):
            security_logger.warning(
                "Invalid or expired password reset code for %s (ID: %s)",
                mask_email(user.email),
                user.id,
            )
            record_audit_event(
                AuditEventType.VERIFICATION_FAILED,
                outcome=AuditOutcome.FAILURE,
                user=user,
                email=user.email,
                request=request,
                metadata={"reason": "invalid_or_expired_code", "flow": "password_reset"},
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Invalid or expired verification code",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        user.set_password(new_password)
        user.save()
        revoked = revoke_user_sessions(user)
        logger.info(
            "Password reset completed for %s (ID: %s); revoked %s sessions",
            mask_email(user.email),
            user.id,
            revoked,
        )
        record_audit_event(
            AuditEventType.PASSWORD_RESET_COMPLETED,
            outcome=AuditOutcome.SUCCESS,
            user=user,
            email=user.email,
            request=request,
            metadata={"revoked_sessions": revoked},
        )
        return success_response(
            "Password reset successfully. Please sign in again.",
            data={"user": serialize_user(user)},
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            "Password reset confirmation",
            "Failed to reset the password.",
        )


@csrf_exempt
@api_view(["POST"])
@permission_classes([IsAuthenticated])
@ratelimit(key="user", rate=settings.RATE_LIMITS["auth"]["request_password_change"], method="POST")
def request_password_change(request: Request):
    """Send a password change verification code to the authenticated user."""
    try:
        user = request.user
        _send_verification_email(user, "password_change")
        record_audit_event(
            AuditEventType.PASSWORD_CHANGE_REQUESTED,
            outcome=AuditOutcome.SUCCESS,
            user=user,
            email=user.email,
            request=request,
        )
        return success_response(
            "We sent a password change code to your email address.",
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            "Password change request",
            "Failed to request a password change code.",
        )


@csrf_exempt
@api_view(["POST"])
@permission_classes([IsAuthenticated])
@ratelimit(key="user", rate=settings.RATE_LIMITS["auth"]["change_password"], method="POST")
def change_password(request: Request):
    """Change the authenticated user's password after verifying the code."""
    try:
        user = request.user
        serializer = PasswordChangeConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            logger.warning(
                "Password change validation failed for %s (ID: %s): %s",
                mask_email(user.email),
                user.id,
                serializer.errors,
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Password change validation failed",
                details={"validation_errors": serializer.errors},
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        code = serializer.validated_data["code"]
        new_password = serializer.validated_data["new_password"]

        if not _verify_code(user, code, "password_change"):
            security_logger.warning(
                "Invalid or expired password change code for %s (ID: %s)",
                mask_email(user.email),
                user.id,
            )
            record_audit_event(
                AuditEventType.VERIFICATION_FAILED,
                outcome=AuditOutcome.FAILURE,
                user=user,
                email=user.email,
                request=request,
                metadata={"reason": "invalid_or_expired_code", "flow": "password_change"},
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Invalid or expired verification code",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        user.set_password(new_password)
        user.save()
        revoked = revoke_user_sessions(user)
        logger.info(
            "Password changed for %s (ID: %s); revoked %s sessions",
            mask_email(user.email),
            user.id,
            revoked,
        )
        record_audit_event(
            AuditEventType.PASSWORD_CHANGED,
            outcome=AuditOutcome.SUCCESS,
            user=user,
            email=user.email,
            request=request,
            metadata={"revoked_sessions": revoked},
        )

        response = success_response(
            "Password changed successfully. Please log in again.",
            data={"user": serialize_user(user)},
            status_code=status.HTTP_200_OK,
        )
        return _clear_auth_cookies(response)
    except Exception as exc:
        return handle_exception(
            exc,
            "Password change",
            "Failed to change the password.",
        )


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
@ratelimit(key="user", rate=settings.RATE_LIMITS["profile"]["view"], method="GET")
@ratelimit(key="user", rate=settings.RATE_LIMITS["profile"]["update"], method="PATCH")
@ratelimit(key="user", rate=settings.RATE_LIMITS["profile"]["delete"], method="DELETE")
def user_profile(request: Request):
    """Get, update, or delete the authenticated user's profile."""
    try:
        user = request.user

        if request.method == "GET":
            logger.debug("Profile retrieved for %s (ID: %s)", mask_email(user.email), user.id)
            return success_response(
                "Profile retrieved successfully",
                data=serialize_user(user),
                status_code=status.HTTP_200_OK,
            )

        if request.method == "PATCH":
            serializer = ProfileUpdateSerializer(instance=user, data=request.data, partial=True)
            if not serializer.is_valid():
                logger.warning(
                    "Profile update validation failed for %s (ID: %s): %s",
                    mask_email(user.email),
                    user.id,
                    serializer.errors,
                )
                return error_response(
                    ErrorType.VALIDATION_ERROR,
                    "Profile update validation failed",
                    details={"validation_errors": serializer.errors},
                    status_code=status.HTTP_400_BAD_REQUEST,
                    log_error=False,
                )

            new_username = serializer.validated_data.get("username")
            if new_username:
                user.username = new_username
                user.save(update_fields=["username"])

            logger.info("Profile updated for %s (ID: %s)", mask_email(user.email), user.id)
            record_audit_event(
                AuditEventType.PROFILE_UPDATED,
                outcome=AuditOutcome.SUCCESS,
                user=user,
                email=user.email,
                request=request,
                metadata={"updated_fields": ["username"] if new_username else []},
            )
            return success_response(
                "Profile updated successfully",
                data=serialize_user(user),
                status_code=status.HTTP_200_OK,
            )

        delete_serializer = DeleteAccountSerializer(data=request.data)
        if not delete_serializer.is_valid():
            logger.warning(
                "Account deletion validation failed for %s (ID: %s): %s",
                mask_email(user.email),
                user.id,
                delete_serializer.errors,
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Account deletion validation failed",
                details={"validation_errors": delete_serializer.errors},
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        code = delete_serializer.validated_data["code"]
        if not _verify_code(user, code, "account_delete"):
            security_logger.warning(
                "Invalid or expired account deletion code for %s (ID: %s)",
                mask_email(user.email),
                user.id,
            )
            record_audit_event(
                AuditEventType.VERIFICATION_FAILED,
                outcome=AuditOutcome.FAILURE,
                user=user,
                email=user.email,
                request=request,
                metadata={"reason": "invalid_or_expired_code", "flow": "account_delete"},
            )
            return error_response(
                ErrorType.VALIDATION_ERROR,
                "Invalid or expired verification code",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        user_id = str(user.id)
        user_email = user.email
        revoked = revoke_user_sessions(user)
        user.delete()
        logger.info(
            "Account deleted for %s (ID: %s); revoked %s sessions",
            mask_email(user_email),
            user_id,
            revoked,
        )
        record_audit_event(
            AuditEventType.ACCOUNT_DELETED,
            outcome=AuditOutcome.SUCCESS,
            user=None,
            email=user_email,
            request=request,
            metadata={"deleted_user_id": user_id, "revoked_sessions": revoked},
        )

        response = success_response(
            "Account deleted successfully.",
            status_code=status.HTTP_200_OK,
        )
        return _clear_auth_cookies(response)
    except Exception as exc:
        return handle_exception(
            exc,
            "User profile",
            "Failed to process the profile request.",
        )


@csrf_exempt
@api_view(["POST"])
@permission_classes([IsAuthenticated])
@ratelimit(key="user", rate=settings.RATE_LIMITS["profile"]["delete"], method="POST")
def request_account_delete(request: Request):
    """Send an account deletion verification code to the authenticated user."""
    try:
        _send_verification_email(request.user, "account_delete")
        record_audit_event(
            AuditEventType.ACCOUNT_DELETE_REQUESTED,
            outcome=AuditOutcome.SUCCESS,
            user=request.user,
            email=request.user.email,
            request=request,
        )
        return success_response(
            "We sent an account deletion code to your email address.",
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            "Account delete request",
            "Failed to request account deletion verification.",
        )


@api_view(["POST", "GET"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["logout"], method=["POST", "GET"])
def logout(request: Request):
    """Logout the user by blacklisting the refresh token and clearing cookies."""
    is_auth = bool(hasattr(request, "user") and request.user.is_authenticated)
    actor_label = mask_email(request.user.email) if is_auth else "Anonymous"
    actor_id = str(request.user.id) if is_auth else None

    try:
        refresh_token = request.COOKIES.get("refresh_token") or request.data.get("refresh")
        response = success_response("Logged out successfully", status_code=status.HTTP_205_RESET_CONTENT)
        _clear_auth_cookies(response)

        token_status = "none"
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
                token_status = "blacklisted"
                logger.info("User logged out: %s (ID: %s)", actor_label, actor_id)
            except Exception:
                token_status = "invalid_or_expired"
                logger.info(
                    "User logged out with invalid/expired refresh token: %s (ID: %s)",
                    actor_label,
                    actor_id,
                )
        else:
            logger.info("User logged out without refresh token: %s (ID: %s)", actor_label, actor_id)

        record_audit_event(
            AuditEventType.LOGOUT,
            outcome=AuditOutcome.SUCCESS,
            user=request.user if is_auth else None,
            email=request.user.email if is_auth else "",
            request=request,
            metadata={"token_status": token_status},
        )
        return response
    except Exception:
        logger.exception("Logout error for %s (ID: %s)", actor_label, actor_id)
        response = success_response("Logged out successfully", status_code=status.HTTP_205_RESET_CONTENT)
        return _clear_auth_cookies(response)


@api_view(["POST"])
@permission_classes([AllowAny])
@ratelimit(key="ip", rate=settings.RATE_LIMITS["auth"]["refresh_token"], method="POST")
def get_access_token(request: Request):
    """Get access token using the refresh token cookie or request body."""
    try:
        from rest_framework_simplejwt.exceptions import TokenError

        refresh_token = request.COOKIES.get("refresh_token") or request.data.get("refresh")

        if not refresh_token:
            security_logger.warning("Access token refresh rejected: missing refresh token")
            record_audit_event(
                AuditEventType.TOKEN_REFRESH_FAILED,
                outcome=AuditOutcome.FAILURE,
                request=request,
                metadata={"reason": "missing_refresh_token"},
            )
            return error_response(
                ErrorType.AUTHENTICATION_ERROR,
                "Refresh token is required",
                status_code=status.HTTP_400_BAD_REQUEST,
                log_error=False,
            )

        try:
            refresh = RefreshToken(refresh_token)
            access_token = str(refresh.access_token)
            logger.debug("Access token refreshed for user_id=%s", refresh.get("user_id"))

            response = success_response(
                "Access token refreshed successfully",
                data={"access": access_token},
                status_code=status.HTTP_200_OK,
            )
            response.set_cookie(
                "access_token",
                access_token,
                max_age=60 * 5,
                httponly=True,
                secure=not settings.DEBUG,
                samesite="Lax",
            )
            return response
        except TokenError as exc:
            security_logger.warning("Access token refresh failed: %s", exc)
            record_audit_event(
                AuditEventType.TOKEN_REFRESH_FAILED,
                outcome=AuditOutcome.FAILURE,
                request=request,
                metadata={"reason": "invalid_or_expired_token"},
            )
            return error_response(
                ErrorType.AUTHENTICATION_ERROR,
                "Invalid or expired refresh token. Please log in again.",
                details={"error": str(exc)},
                status_code=status.HTTP_401_UNAUTHORIZED,
                log_error=False,
            )
    except Exception as exc:
        return handle_exception(
            exc,
            context="token_refresh",
            user_message="Failed to refresh access token. Please log in again.",
        )


@api_view(["POST", "GET"])
@permission_classes([IsAuthenticated])
@ratelimit(key="user_or_ip", rate=settings.RATE_LIMITS["api"]["general"], method=["POST", "GET"])
def is_authenticated(request: Request):
    """Check if the user is authenticated."""
    try:
        return success_response(
            "User is authenticated",
            data=serialize_user(request.user),
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            context="authentication_check",
            user_message="Failed to verify authentication status",
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@ratelimit(key="user", rate=settings.RATE_LIMITS["api"]["general"], method="GET")
def is_admin(request: Request):
    """Check if the authenticated user has admin privileges."""
    try:
        user = request.user
        is_admin_user = user.is_staff or user.is_superuser
        logger.debug("Admin check for %s (ID: %s): %s", mask_email(user.email), user.id, is_admin_user)
        return success_response(
            "Admin status retrieved",
            data={"is_admin": is_admin_user},
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            context="is_admin_check",
            user_message="Failed to verify admin status. Please try again later.",
        )
