# Flow 004 — Admin Audit Logs Pagination

## Entry Point
- **HTTP Endpoint:** `GET /api/admin/audit-logs/` → `backend/backend/urls.py` → `backend/admin/urls.py` (`name="admin_audit_logs"`) → `backend/admin/views.py::audit_logs_list`.

---

## Execution Order (Entry → Outcome)
1. Request enters `audit_logs_list(request)` after DRF authentication, `IsStaffOrAdmin.has_permission(request, view)` (`backend/utils/permissions.py`), and `@ratelimit` checks.
2. `AuditLog.objects.order_by("-created_at", "-id")` initializes a deterministically ordered queryset.
3. Optional query filters are validated and applied in order:
   - `event_type` (validated against `AuditEventType.values` → 400 on invalid)
   - `outcome` (validated against `AuditOutcome.values` → 400 on invalid)
   - `user_id` (parsed via `UUID(...)` → 400 on invalid)
   - `ip_address` (stripped exact match)
4. A `rest_framework.pagination.PageNumberPagination` instance is configured (`page_size=50`, `page_size_query_param="page_size"`, `max_page_size=200`).
5. `paginator.paginate_queryset(queryset, request)` slices the queryset for the requested `page` and clamped `page_size`:
   - If `page` is invalid or out of range, DRF raises `rest_framework.exceptions.NotFound`, which is caught and returned via `error_response(ErrorType.NOT_FOUND, "Invalid page.", status_code=404, log_error=False)`.
6. `AuditLogSerializer(page, many=True).data` serializes only the current page's rows.
7. `success_response(...)` returns HTTP 200 with `data` containing `items`, `count`, `page`, `page_size`, `total_pages`, `next`, and `previous`.
8. Any unexpected exception is delegated to `utils.error_handler.handle_exception(...)`.

---

## Call Graph

```text
GET /api/admin/audit-logs/?page=1&page_size=50&...
  └── backend/admin/urls.py
        └── backend/admin/views.py::audit_logs_list
              ├── utils/permissions.py::IsStaffOrAdmin.has_permission
              ├── AuditLog.objects.order_by("-created_at", "-id").filter(...)
              ├── rest_framework.pagination.PageNumberPagination
              │     ├── paginate_queryset(queryset, request)
              │     │     └── [NotFound] → utils/error_handler.py::error_response (404)
              │     ├── get_page_size(request)
              │     ├── get_next_link()
              │     └── get_previous_link()
              ├── backend/admin/serializers.py::AuditLogSerializer
              └── utils/error_handler.py::success_response (200)
```

---

## What Changed in This Cycle
- **`backend/admin/views.py`**: Replaced manual `limit` query param parsing and `queryset[:limit]` slicing with DRF's `PageNumberPagination` (`DEFAULT_PAGE_SIZE = 50`, `MAX_PAGE_SIZE = 200`), deterministic `("-created_at", "-id")` ordering, 404 handling for invalid `page`, pagination metadata in `data`, and removed the unused `IsAuthenticated` import.
- **`backend/admin/tests.py`**: Added `test_audit_logs_pagination` covering multi-page slicing, metadata, non-overlapping pages, `MAX_PAGE_SIZE` clamping, and 404 on out-of-range pages.
- **`decisions.md`** & **`docs/flows/004-audit-logs-pagination.md`**: Logged the pagination decision and execution flow.
