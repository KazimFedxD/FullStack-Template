# Flow 003 — Backend Logging, Security Routing & `admin.AuditLog` Storage

## Entry Points
- **Django Startup / Config:** `backend/backend/settings.py` calls `build_logging_config(BASE_DIR, DEBUG)` from `backend/backend/logging_config.py` to configure Python's `logging` subsystem.
- **HTTP Requests:** `backend/backend/middleware.py::RequestLoggingMiddleware` wraps every HTTP request/response/exception cycle.
- **Auth & Security Operations:** `backend/usermanagement/views.py`, `backend/usermanagement/models.py`, `backend/utils/permissions.py`, `backend/utils/error_handler.py`, `backend/utils/sanitizer.py`, and `backend/utils/encryption.py`.
- **Admin Audit Query API:** `GET /api/admin/audit-logs/` → `backend/admin/urls.py` → `backend/admin/views.py::audit_logs_list`.
- **Celery Workers & Beat:** `backend/backend/celery.py` (`configure_celery_logging`, `log_task_prerun`, `log_task_postrun`, `log_task_retry`, `log_task_failure`).
- **Startup Patch Sync:** `python manage.py sync_patches` → `backend/api/management/commands/sync_patches.py::Command.handle`.

---

## Execution Order (Entry → Outcome)

### 1. HTTP Request Logging Flow
1. `RequestLoggingMiddleware.process_request(request)` records `request.start_time = time.monotonic()`.
2. Request traverses Django/DRF views (authentication, permissions, rate limiting, business logic).
3. If an unhandled exception escapes, `RequestLoggingMiddleware.process_exception(request, exception)` masks user PII via `utils.sanitizer.mask_email()`, extracts real IP via `get_client_ip(request)`, and emits `logger.exception(...)` on `api.requests` → `console`, `django.log`, `api.log`, and `errors.log`.
4. `RequestLoggingMiddleware.process_response(request, response)`:
   - Checks `_is_silent_success_path(path)` when `status_code < 400` and skips noisy 2xx/3xx crawler/static/auth-poll paths.
   - Extracts masked user context (`_extract_user_context`) and real client IP (`get_client_ip`).
   - Emits `INFO` (2xx/3xx), `WARNING` (4xx), or `ERROR` (5xx) on `api.requests` with structured `extra=request_data` (single-encoded JSON in `api.log` and `errors.log`, verbose line in `django.log` and `console`).

### 2. Auth, Security & `admin.AuditLog` Flow
1. An auth view (`register`, `login`, `verify`, `reset_password`, `change_password`, `user_profile`, `logout`, `get_access_token`), model method (`AuthAccManager.create_superuser`), or security utility (`IsStaff`, `IsAdmin`, `APIKeyPermission`, `ratelimit_exception_handler`, `sanitize_text`, `decrypt`) runs.
2. Normal lifecycle completions log once at `INFO` to `usermanagement` (with `user.id` and `mask_email()`), stored in `django.log`.
3. Security warnings/denials log at `WARNING` to `security` (`security.log` + `django.log`), and call `admin.services.record_audit_event(...)`:
   - Resolves authenticated user (or `None`), masks email via `utils.sanitizer.mask_email()`, normalizes client IP via `backend.middleware.get_client_ip()` + `ipaddress.ip_address()`, captures truncated `user_agent` and `path`.
   - Inserts an immutable `admin.models.AuditLog` row (wrapped in `try/except` logging failures to `admin` → `errors.log` so DB hiccups never break requests).
4. Staff/admin users query persisted events via `GET /api/admin/audit-logs/` (`IsAuthenticated` + `IsStaff`) with optional `event_type`, `outcome`, `user_id`, `ip_address`, and `limit` filters.

### 3. Exception Handling Flow (`utils/error_handler.py::handle_exception`)
1. View `except Exception as exc:` delegates to `handle_exception(exc, context, user_message)`.
2. `IntegrityError`, `DjangoValidationError`, `DRFValidationError`, and `ValueError` log once at `WARNING` (`utils` → `django.log`; never polluting `errors.log`).
3. `PermissionError` logs once at `WARNING` (`security` → `security.log` + `django.log`).
4. `DatabaseError` and unexpected `Exception` log once via `logger.exception(...)` (`utils` → `django.log` + `errors.log` with full stack trace).
5. All branches call `error_response(..., log_error=False)` to prevent duplicate logging.

### 4. Celery Logging Flow
1. Celery starts with `CELERY_WORKER_HIJACK_ROOT_LOGGER = False` and triggers `@setup_logging.connect` → `configure_celery_logging()` → `logging.config.dictConfig(settings.LOGGING)`.
2. Task lifecycle signals log `task_prerun` (`DEBUG`), `task_postrun` (`INFO` with `duration_ms`), `task_retry` (`WARNING`), and `task_failure` (`ERROR` with `exc_info`) on `celery` → `celery.log` (+ `errors.log` on failures).

---

## Call Graph

```text
backend/backend/settings.py
  └── build_logging_config(BASE_DIR, DEBUG) [backend/backend/logging_config.py]
        └── configures handlers: console, django.log, errors.log, security.log, api.log, celery.log, database.log
        └── configures loggers: root, django, django.request, django.security, django.db.backends,
                                security, usermanagement, admin, api, api.requests, celery, utils, backend

HTTP Request
  └── RequestLoggingMiddleware [backend/backend/middleware.py]
        ├── get_client_ip(request)
        ├── mask_email(email) [backend/utils/sanitizer.py]
        └── api.requests logger → console, django.log, api.log, errors.log (5xx)

Auth / Security Event
  ├── usermanagement/views.py | usermanagement/models.py | utils/permissions.py | utils/error_handler.py | utils/sanitizer.py
  ├── usermanagement / security logger → django.log, security.log (WARN+), errors.log (ERROR+)
  └── record_audit_event() [backend/admin/services.py]
        ├── get_client_ip() [backend/backend/middleware.py]
        ├── mask_email() [backend/utils/sanitizer.py]
        └── AuditLog.objects.create(...) [backend/admin/models.py]

GET /api/admin/audit-logs/
  └── admin/urls.py → admin/views.py::audit_logs_list
        ├── IsStaff.has_permission() [backend/utils/permissions.py] (denials → security.log + AuditLog)
        └── AuditLogSerializer [backend/admin/serializers.py]

Celery Worker / Beat
  └── backend/backend/celery.py
        ├── configure_celery_logging() → logging.config.dictConfig(settings.LOGGING)
        └── task_prerun / task_postrun / task_retry / task_failure → celery logger → celery.log + errors.log
```

---

## What Changed in This Cycle

- **`backend/backend/logging_config.py`**: Added `build_logging_config()`, replaced deprecated `pythonjsonlogger.jsonlogger.JsonFormatter` with `pythonjsonlogger.json.JsonFormatter`, added `encoding='utf-8'` and `delay=True`, attached `error_file` to all loggers, added `root`, `security`, `admin`, `api.requests`, and `backend` loggers, and gated `django.db.backends` level on `DEBUG`.
- **`backend/backend/settings.py`** & **`backend/backend/urls.py`**: Added `CELERY_WORKER_HIJACK_ROOT_LOGGER = False`, wired `build_logging_config(BASE_DIR, DEBUG)`, and removed dangling `django.contrib.admin` / `django.contrib.messages` references.
- **`backend/backend/middleware.py`**: Switched to `api.requests` logger, added shared `get_client_ip()`, masked user emails, skipped noisy 2xx/3xx paths, and passed structured `extra` fields without double-JSON encoding.
- **`backend/backend/celery.py`**: Added `@setup_logging.connect` hook, task lifecycle signals (`prerun`/`postrun`/`retry`/`failure`), and replaced `print()` in `debug_task` with `logger.debug()`.
- **`backend/admin/` (`models.py`, `services.py`, `serializers.py`, `views.py`, `urls.py`, `admin.py`, `tests.py`)**: Implemented `AuditLog`, `AuditEventType`, `AuditOutcome`, fail-safe `record_audit_event()`, `AuditLogSerializer`, read-only `GET /api/admin/audit-logs/`, and tests.
- **`backend/utils/` (`sanitizer.py`, `__init__.py`, `error_handler.py`, `permissions.py`, `mail.py`, `encryption.py`, `consumer.py`, `tests.py`)**: Centralized `mask_email()`, fixed `handle_exception()` (single-logged, traceback-preserving 5xx, WARNING-level 4xx), routed rate-limit/permission/XSS/decryption security events to `security` + `AuditLog`, removed import-time mail warnings, fixed WebSocket log levels/payload logging, and added tests.
- **`backend/usermanagement/` (`models.py`, `services.py`, `views.py`, `tests.py`)**: Added missing security warnings & `AuditLog` recording across all auth/account lifecycle flows, fixed raw PII leaks in `logout`, caught `ValueError` in verification code checks, downgraded routine reads (`GET /user/profile/`, `is_admin`, happy-path token refresh) to `DEBUG`, logged session revocation errors, and added tests.
- **`backend/api/` (`views/general.py`, `views/patches.py`, `management/commands/sync_patches.py`, `tests/test_sync_patches.py`)**: Removed import-time warnings, masked contact-form PII, deduplicated contact logs, removed unused/noisy read logs, and added logging to `sync_patches`.
- **`.github/instructions/LOGGING_STANDARDS.instruction.md`**, **`decisions.md`**, & **`docs/flows/003-logging-audit-and-storage.md`**: Synced documentation, logged architectural decisions, and documented execution flow.
