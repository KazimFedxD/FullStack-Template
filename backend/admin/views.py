from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from usermanagement.models import AuthAcc
from utils.error_handler import (
    ErrorType,
    error_response,
    handle_exception,
    parse_serializer_errors,
    success_response,
)
from utils.permissions import IsStaffOrAdmin
from utils.sanitizer import mask_email

from .models import AuditEventType, AuditLog, AuditOutcome
from .serializers import AdminUserSerializer, AdminUserUpdateSerializer, AuditLogSerializer
from .services import record_audit_event

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

security_logger = logging.getLogger("security")


def _paginate_queryset(
    queryset: QuerySet[Any],
    request: Request,
    serializer_class: type,
) -> tuple[dict[str, Any] | None, Response | None]:
    # ponytail: offset-based PageNumberPagination; switch to CursorPagination if deep-page scans slow down
    paginator = PageNumberPagination()
    paginator.page_size = DEFAULT_PAGE_SIZE
    paginator.page_size_query_param = "page_size"
    paginator.max_page_size = MAX_PAGE_SIZE

    try:
        page = paginator.paginate_queryset(queryset, request)
    except NotFound:
        return None, error_response(
            ErrorType.NOT_FOUND,
            "Invalid page.",
            status_code=status.HTTP_404_NOT_FOUND,
            log_error=False,
        )

    items = serializer_class(page, many=True).data
    return (
        {
            "items": items,
            "count": paginator.page.paginator.count,
            "page": paginator.page.number,
            "page_size": paginator.get_page_size(request),
            "total_pages": paginator.page.paginator.num_pages,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
        },
        None,
    )


def _parse_bool_param(request: Request, name: str) -> bool | None:
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return None
    normalized = raw.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise ValueError(f"Invalid {name} filter; expected 'true' or 'false'.")


@api_view(["GET"])
@permission_classes([IsStaffOrAdmin])
@ratelimit(key="user", rate=settings.RATE_LIMITS["api"]["general"], method="GET")
def audit_logs_list(request: Request) -> Response:
    """Return paginated read-only audit log entries for staff/admin users with optional filters."""
    try:
        queryset = AuditLog.objects.order_by("-created_at", "-id")

        event_type = request.query_params.get("event_type")
        if event_type:
            if event_type not in AuditEventType.values:
                return error_response(
                    ErrorType.VALIDATION_ERROR,
                    "Invalid event_type filter.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    log_error=False,
                )
            queryset = queryset.filter(event_type=event_type)

        outcome = request.query_params.get("outcome")
        if outcome:
            if outcome not in AuditOutcome.values:
                return error_response(
                    ErrorType.VALIDATION_ERROR,
                    "Invalid outcome filter.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    log_error=False,
                )
            queryset = queryset.filter(outcome=outcome)

        user_id = request.query_params.get("user_id")
        if user_id:
            try:
                parsed_user_id = UUID(user_id)
            except ValueError:
                return error_response(
                    ErrorType.VALIDATION_ERROR,
                    "Invalid user_id filter; expected a valid UUID.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    log_error=False,
                )
            queryset = queryset.filter(user_id=parsed_user_id)

        ip_address = request.query_params.get("ip_address")
        if ip_address:
            queryset = queryset.filter(ip_address=ip_address.strip())

        data, err = _paginate_queryset(queryset, request, AuditLogSerializer)
        if err is not None:
            return err

        return success_response(
            message="Audit logs retrieved successfully.",
            data=data,
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            context="audit_logs_list",
            user_message="Failed to load audit logs.",
        )


class AdminUsersView(APIView):
    """List paginated users (GET) and update user flags (PATCH/PUT) on /api/admin/users/."""

    permission_classes = [IsStaffOrAdmin]

    @method_decorator(
        ratelimit(key="user", rate=settings.RATE_LIMITS["api"]["general"], method="GET")
    )
    def get(self, request: Request) -> Response:
        try:
            queryset = AuthAcc.objects.order_by("-is_superuser", "-is_staff", "email", "id")

            search = (request.query_params.get("search") or "").strip()
            if search:
                queryset = queryset.filter(
                    Q(email__icontains=search) | Q(username__icontains=search)
                )

            for flag in ("verified", "is_staff", "is_superuser", "is_active"):
                try:
                    parsed = _parse_bool_param(request, flag)
                except ValueError as exc:
                    return error_response(
                        ErrorType.VALIDATION_ERROR,
                        str(exc),
                        status_code=status.HTTP_400_BAD_REQUEST,
                        log_error=False,
                    )
                if parsed is not None:
                    queryset = queryset.filter(**{flag: parsed})

            data, err = _paginate_queryset(queryset, request, AdminUserSerializer)
            if err is not None:
                return err

            return success_response(
                message="Users retrieved successfully.",
                data=data,
                status_code=status.HTTP_200_OK,
            )
        except Exception as exc:
            return handle_exception(
                exc,
                context="admin_users_list",
                user_message="Failed to load users.",
            )

    def _update_user(self, request: Request) -> Response:
        try:
            serializer = AdminUserUpdateSerializer(data=request.data)
            if not serializer.is_valid():
                return error_response(
                    ErrorType.VALIDATION_ERROR,
                    parse_serializer_errors(serializer.errors),
                    details={"validation_errors": serializer.errors},
                    status_code=status.HTTP_400_BAD_REQUEST,
                    log_error=False,
                )

            validated = dict(serializer.validated_data)
            user_id = validated.pop("user_id")
            if not validated:
                return error_response(
                    ErrorType.VALIDATION_ERROR,
                    "Provide at least one field to update: verified, is_staff, is_superuser, is_active.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    log_error=False,
                )

            target_user = AuthAcc.objects.filter(id=user_id).first()
            if target_user is None:
                return error_response(
                    ErrorType.NOT_FOUND,
                    "User not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                    log_error=False,
                )

            actor = request.user
            if not actor.is_superuser:
                if target_user.is_superuser:
                    return error_response(
                        ErrorType.PERMISSION_DENIED,
                        "Only superusers can modify superuser accounts.",
                        status_code=status.HTTP_403_FORBIDDEN,
                        log_error=False,
                    )
                if "is_superuser" in validated or "is_staff" in validated:
                    return error_response(
                        ErrorType.PERMISSION_DENIED,
                        "Only superusers can modify staff or admin privileges.",
                        status_code=status.HTTP_403_FORBIDDEN,
                        log_error=False,
                    )

            if target_user.id == actor.id:
                if validated.get("is_active") is False:
                    return error_response(
                        ErrorType.VALIDATION_ERROR,
                        "You cannot deactivate your own account.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        log_error=False,
                    )
                if actor.is_superuser and validated.get("is_superuser") is False:
                    return error_response(
                        ErrorType.VALIDATION_ERROR,
                        "You cannot remove your own superuser status.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        log_error=False,
                    )
                next_staff = validated.get("is_staff", target_user.is_staff)
                next_super = validated.get("is_superuser", target_user.is_superuser)
                if not (next_staff or next_super):
                    return error_response(
                        ErrorType.VALIDATION_ERROR,
                        "You cannot remove your own admin access.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                        log_error=False,
                    )

            changes: dict[str, dict[str, bool]] = {}
            for field, new_value in validated.items():
                old_value = getattr(target_user, field)
                if old_value != new_value:
                    setattr(target_user, field, new_value)
                    changes[field] = {"from": old_value, "to": new_value}

            if changes:
                target_user.save(update_fields=list(changes.keys()))
                security_logger.warning(
                    "Admin %s updated user %s (%s): %s",
                    mask_email(actor.email),
                    mask_email(target_user.email),
                    target_user.id,
                    changes,
                )
                record_audit_event(
                    AuditEventType.PROFILE_UPDATED,
                    outcome=AuditOutcome.WARNING,
                    user=actor,
                    request=request,
                    metadata={
                        "admin_action": True,
                        "target_user_id": str(target_user.id),
                        "target_email_masked": mask_email(target_user.email),
                        "changes": changes,
                    },
                )

            return success_response(
                message="User settings updated successfully.",
                data={"user": AdminUserSerializer(target_user).data},
                status_code=status.HTTP_200_OK,
            )
        except Exception as exc:
            return handle_exception(
                exc,
                context="admin_user_update",
                user_message="Failed to update user settings.",
            )

    @method_decorator(
        ratelimit(key="user", rate=settings.RATE_LIMITS["api"]["general"], method="PATCH")
    )
    def patch(self, request: Request) -> Response:
        return self._update_user(request)

    @method_decorator(
        ratelimit(key="user", rate=settings.RATE_LIMITS["api"]["general"], method="PUT")
    )
    def put(self, request: Request) -> Response:
        return self._update_user(request)
