from __future__ import annotations

from uuid import UUID

from django.conf import settings
from django_ratelimit.decorators import ratelimit
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response

from utils.error_handler import ErrorType, error_response, handle_exception, success_response
from utils.permissions import IsStaffOrAdmin

from .models import AuditEventType, AuditLog, AuditOutcome
from .serializers import AuditLogSerializer

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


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

        # ponytail: offset-based PageNumberPagination; switch to CursorPagination if deep-page scans slow down
        paginator = PageNumberPagination()
        paginator.page_size = DEFAULT_PAGE_SIZE
        paginator.page_size_query_param = "page_size"
        paginator.max_page_size = MAX_PAGE_SIZE

        try:
            page = paginator.paginate_queryset(queryset, request)
        except NotFound:
            return error_response(
                ErrorType.NOT_FOUND,
                "Invalid page.",
                status_code=status.HTTP_404_NOT_FOUND,
                log_error=False,
            )

        items = AuditLogSerializer(page, many=True).data
        return success_response(
            message="Audit logs retrieved successfully.",
            data={
                "items": items,
                "count": paginator.page.paginator.count,
                "page": paginator.page.number,
                "page_size": paginator.get_page_size(request),
                "total_pages": paginator.page.paginator.num_pages,
                "next": paginator.get_next_link(),
                "previous": paginator.get_previous_link(),
            },
            status_code=status.HTTP_200_OK,
        )
    except Exception as exc:
        return handle_exception(
            exc,
            context="audit_logs_list",
            user_message="Failed to load audit logs.",
        )
