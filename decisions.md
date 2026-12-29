# Architectural Decisions Log

## 2026-12-28 17:26 — Migrate email templates to Jinja2 with centralized `styles.css`
**Decision:** Replace the legacy `backend/email_templates/base.html` + `str.format()` string concatenation in `backend/utils/mail.py::get_template()` with a Jinja2 `Environment` (`FileSystemLoader`, HTML/XML autoescaping, `StrictUndefined`, and `None`-to-`""` finalization). Delete `base.html`, introduce a centralized `backend/email_templates/styles.css`, and make each email template a complete HTML5 file that inlines shared styles via `{% include "styles.css" %}` inside `<style>`.
**Why:**
- Eliminates brittle split HTML fragments (`base.html` ending mid-`<body>` and templates omitting document headers) and fixes pre-existing HTML/CSS defects (duplicated `<div class="container">`, unclosed `.weather-condition` rule, leftover `.weather-*` classes).
- Keeps a single centralized CSS stylesheet so styling stays consistent across all email templates while still inlining `<style>` blocks for email client compatibility.
- Preserves the exact `get_template(template_name: str, **kwargs: Any) -> str` API and existing `sendmail()` / caller infrastructure while adding CWD-independent template lookup, XSS autoescaping, and strict variable-presence validation (allowing explicit `None` or `""` values without printing `"None"`).
**Rejected:**
- **Fully inlined per-template CSS with no shared stylesheet:** Rejected because duplicating CSS across every email template makes visual consistency hard to maintain.
- **Jinja2 `{% extends "base.html" %}` template inheritance:** Rejected because the goal is one complete, self-contained HTML file per template with shared CSS only, rather than splitting HTML layout across multiple template files.
- **Default Jinja2 `Undefined`:** Rejected because silently rendering missing variables as empty strings can send broken emails; `StrictUndefined` ensures every referenced variable exists in `kwargs`.

## 2026-12-28 17:35 — Replace Tailwind CSS 4 with Tailwind CSS 3.4.19
**Decision:** Downgrade `frontend/` from Tailwind CSS 4 (`tailwindcss@^4.1.17` + `@tailwindcss/postcss@^4.1.17`) to Tailwind CSS 3 (`tailwindcss@^3.4.19`) using the standard PostCSS plugin pair (`tailwindcss` + `autoprefixer`) in `frontend/postcss.config.js`, convert `frontend/tailwind.config.js` to ESM (`export default`) with `./index.html` included in `content`, and wrap the global resets in `frontend/src/index.css` inside `@layer base`.
**Why:**
- Every component in `frontend/src/` and the directives in `frontend/src/index.css` (`@tailwind base; @tailwind components; @tailwind utilities;`) were already authored for Tailwind CSS v3. Under v4 without `@import "tailwindcss";`, theme tokens were never loaded and theme-dependent utilities (colors, spacing, shadows, backdrop blur, gradients) were omitted from the production bundle (5.32 kB vs 15.96 kB after switching to v3).
- Converting `tailwind.config.js` from CommonJS `module.exports` to ESM `export default` matches `"type": "module"` in `frontend/package.json` as well as `postcss.config.js`, `vite.config.js`, and `eslint.config.js`.
- Wrapping custom element resets (`*`, `html`, `body`, `#root`, `code`, `a`, `::selection`) inside `@layer base` guarantees Tailwind v3 outputs them before component and utility rules.
**Rejected:**
- **Migrating `src/index.css` and Vite config to Tailwind CSS 4 (`@import "tailwindcss"` / `@tailwindcss/vite`):** Rejected because the explicit requirement is to standardize on Tailwind CSS 3, which matches the existing config-file architecture and utility classes across the template.
- **Renaming `tailwind.config.js` to `tailwind.config.cjs`:** Rejected because the rest of the frontend toolchain uses native ESM `.js` configuration files under `"type": "module"`.


## 2026-12-28 18:52 — Overhaul backend logging routing, noise filtering, PII masking, and `admin.AuditLog`
**Decision:** Refactor `backend/backend/logging_config.py` (`build_logging_config`), switch `RequestLoggingMiddleware` from `django.request` to a dedicated `api.requests` logger with silent-success path filtering and structured `extra` JSON fields, attach `error_file` (`errors.log`) to every application and `root` logger, add dedicated `security` and `admin` loggers, hook Celery worker/beat logging and task lifecycle signals in `backend/backend/celery.py`, centralize `mask_email()` in `backend/utils/sanitizer.py`, fix `utils/error_handler.py::handle_exception()` (single-logged, traceback-preserving 5xx, WARNING-level 4xx), and persist auth/security audit events to `admin.AuditLog` with a read-only staff endpoint `GET /api/admin/audit-logs/`. Also remove dangling `django.contrib.admin` / `django.contrib.messages` references from `backend/urls.py` and `backend/settings.py` now that custom app `admin` replaces `django.contrib.admin`.
**Why:**
- Previously, `RequestLoggingMiddleware` wrote to `django.request` (`level=ERROR`), silently dropping 100% of 2xx/3xx and 4xx request logs; `error_file` was attached only to `django.request` so `api`, `usermanagement`, `utils`, and `celery` errors never reached `errors.log`; Celery hijacked logging by default; and security events (failed logins, rate limits, permission denials, XSS detections) either lacked logging or bypassed `security.log`.
- Eliminating import-time env warnings, routine read-endpoint `INFO` logs, duplicate attempt+outcome entries, double-logged exceptions, and 4xx-as-`ERROR` misclassifications ensures log files stay high-signal without losing operational visibility.
- Placing `AuditLog` and `record_audit_event()` in the dedicated `admin` app (with `on_delete=models.SET_NULL` and masked emails) keeps security audit trails queryable, immutable via API, and preserved even after account deletion, while moving `mask_email()` into `utils/sanitizer.py` prevents circular imports across apps.
**Rejected:**
- **Storing `AuditLog` in `usermanagement`:** Rejected because the project introduces a dedicated `admin` app to own administrative/audit models and read-only admin endpoints.
- **Keeping `RequestLoggingMiddleware` on `django.request` or embedding `json.dumps()` inside log messages:** Rejected because lowering `django.request` causes double logging with Django's internal handler, and `json.dumps()` inside message strings produces double-encoded JSON in `JsonFormatter`.
- **Logging every read endpoint and crawler path at `INFO`:** Rejected because routine reads (`/robots.txt`, `/sitemap.xml`, `/api/auth/user/authenticated/`, `GET /api/auth/user/profile/`, `GET /api/is_admin/`, happy-path token refreshes) create high-volume noise without debugging value; 4xx/5xx on those paths remain logged.

## 2026-12-29 19:08 — Add DRF `PageNumberPagination` to `GET /api/admin/audit-logs/`
**Decision:** Replace manual `limit` slicing in `backend/admin/views.py::audit_logs_list` with DRF's built-in `PageNumberPagination` (`page`, `page_size`, default `50`, max `200`), deterministic `order_by("-created_at", "-id")`, 404 handling for `NotFound` invalid pages, and pagination metadata (`count`, `page`, `page_size`, `total_pages`, `next`, `previous`) inside the standard `success_response` envelope.
**Why:**
- Reuses DRF's built-in paginator (already installed) instead of hand-rolling offset/page parsing, clamping, and `next`/`previous` link building with preserved filter query params.
- Deterministic `("-created_at", "-id")` ordering prevents duplicate/skipped rows across page boundaries when events share identical timestamps.
- Explicitly catching `rest_framework.exceptions.NotFound` prevents out-of-range `?page=` requests from falling through `handle_exception` as HTTP 500.
**Rejected:**
- **`LimitOffsetPagination`:** Rejected because page-numbered pagination (`page`, `total_pages`) maps more naturally to admin table UIs and no existing callers pass `limit`/`offset`.
- **`CursorPagination`:** Rejected for now because audit log tables in this template don't yet need keyset pagination for deep offsets and lack direct page jumping; can be swapped in if offset scans become a bottleneck.
- **Custom paginator class / global `REST_FRAMEWORK["DEFAULT_PAGINATION_CLASS"]`:** Rejected because only one endpoint currently paginates; configuring `PageNumberPagination` directly in `audit_logs_list` avoids premature abstraction and unexpected global response changes.

## 2026-12-29 19:27 — Add frontend Admin Console with live `/api/is_admin/` gating and user management endpoints
**Decision:** Add paginated user-management endpoints (`GET /api/admin/users/`, `PATCH /api/admin/users/<uuid:user_id>/`) to `backend/admin/views.py` using a shared `_paginate_queryset()` helper, enforce superuser-only privilege escalation guards and self-lockout blocks, record admin edits in `AuditLog` (`PROFILE_UPDATED` + `metadata.admin_action=True`), extract a shared `TopNav` showing the `Admin` link strictly when `GET /api/is_admin/` returns `true` (continuously re-checked via `AuthContext` polling, focus/visibility events, and `AdminRoute` mount verification), and build a sidebar-driven `/admin` console with `Users` (`/admin`, `/admin/users`) and `Audit Logs` (`/admin/logs`) tabs.
**Why:**
- Keeping `Admin` taskbar visibility and `/admin/*` route access tied exclusively to live `GET /api/is_admin/` responses ensures UI state never drifts from backend privileges and revokes access promptly without relying on stale `localStorage`.
- Splitting staff vs. superuser update rules prevents non-superuser staff from self-promoting to superuser or modifying superuser accounts, while self-lockout checks prevent accidental loss of admin access.
- Reusing existing `AuthAcc` fields (`last_login`, `is_active`, `verified`, `is_staff`, `is_superuser`) and `AuditEventType.PROFILE_UPDATED` delivers full user administration and auditability with zero schema migrations.
**Rejected:**
- **Adding a `last_active` timestamp column + request middleware write:** Rejected to avoid schema migrations and periodic DB writes on every authenticated request; `last_login` + `is_active` cover current needs.
- **Trusting cached `user.is_staff` / `localStorage` for Admin navigation:** Rejected because cached flags do not reflect live privilege changes until a full profile refresh.
- **Duplicating `<header>` markup across `HomePage`, `AuthPageShell`, and `AdminLayout`:** Rejected in favor of a single `TopNav` component so the conditional `Admin` link stays consistent everywhere.

## 2026-12-29 19:32 — Consolidate admin user list and update into `AdminUsersView(APIView)` on `/api/admin/users/`
**Decision:** Replace the two function-based views (`admin_users_list` and `admin_user_update`) and split routes (`/api/admin/users/` and `/api/admin/users/<uuid:user_id>/`) with a single DRF `AdminUsersView(APIView)` mounted at `path("users/", AdminUsersView.as_view(), name="admin_users")`, handling `GET` (paginated user listing) and `PATCH`/`PUT` (flag updates with required `user_id` UUID in the JSON payload), decorated per-method with `@method_decorator(ratelimit(...))`.
**Why:**
- Consolidates related REST verbs onto one cohesive class-based DRF view and one URL route (`/api/admin/users/`) with shared `permission_classes = [IsStaffOrAdmin]`.
- Applying `@method_decorator(ratelimit(...))` on `get`/`patch`/`put` (rather than `dispatch`) guarantees DRF authentication and permissions execute before rate-limit key extraction.
- Validating `user_id` in `AdminUserUpdateSerializer` provides consistent 400 validation errors for missing/malformed UUIDs while keeping the update handler (`_update_user`) shared cleanly across `PATCH` and `PUT`.
**Rejected:**
- **Keeping two separate FBV routes (`/users/` and `/users/<id>/`):** Rejected in favor of a single `APIView` endpoint handling both read and update verbs as requested.
- **Decorating `dispatch()` with `ratelimit`:** Rejected because `dispatch()` runs before DRF `APIView.initial()`, which would evaluate rate-limit user keys before DRF authentication runs.
