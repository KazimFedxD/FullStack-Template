# Flow 006 — Unified `AdminUsersView(APIView)` on `/api/admin/users/`

## Entry Point
- **HTTP Endpoint:** `GET | PATCH | PUT /api/admin/users/` → `backend/backend/urls.py` → `backend/admin/urls.py` (`name="admin_users"`) → `backend/admin/views.py::AdminUsersView.as_view()`.
- **Frontend Caller:** `frontend/src/utils/admin.js` (`fetchAdminUsers` → `GET`, `updateAdminUser` → `PATCH` with `{ user_id, ...flags }`) invoked by `frontend/src/pages/admin/AdminUsersTab.jsx`.

---

## Execution Order (Entry → Outcome)

### 1. Request Dispatch & Auth
1. DRF `APIView.dispatch()` initializes the `Request` and runs `initial()` → authentication + `IsStaffOrAdmin.has_permission()`.
2. Method dispatch routes to `AdminUsersView.get()`, `AdminUsersView.patch()`, or `AdminUsersView.put()`, each wrapped in `@method_decorator(ratelimit(key="user", rate=settings.RATE_LIMITS["api"]["general"], method=...))`.

### 2. List Flow (`GET /api/admin/users/`)
1. `AdminUsersView.get(request)` builds `AuthAcc.objects.order_by("-is_superuser", "-is_staff", "email", "id")`.
2. Applies optional `search` (`email`/`username` icontains) and boolean filters (`verified`, `is_staff`, `is_superuser`, `is_active`) via `_parse_bool_param()`.
3. Paginates and serializes via `_paginate_queryset(queryset, request, AdminUserSerializer)` and returns HTTP 200 via `success_response()`.

### 3. Update Flow (`PATCH` / `PUT /api/admin/users/`)
1. `patch()` / `put()` delegate to `AdminUsersView._update_user(request)`.
2. `AdminUserUpdateSerializer` validates `user_id` (required UUID) and optional boolean flags (`verified`, `is_staff`, `is_superuser`, `is_active`); missing/invalid `user_id` or empty flag set returns HTTP 400.
3. Looks up `AuthAcc` by `user_id` (404 if not found).
4. Enforces non-superuser escalation blocks (403) and self-lockout checks (400).
5. Persists changed fields via `target_user.save(update_fields=...)`, logs a `WARNING` to `security`, records an `AuditLog` entry via `record_audit_event()`, and returns HTTP 200 with `AdminUserSerializer(target_user).data`.

---

## Call Graph

```text
frontend/src/pages/admin/AdminUsersTab.jsx
  ├── fetchAdminUsers(params) [frontend/src/utils/admin.js]
  │     └── GET /api/admin/users/?...
  │           └── AdminUsersView.get() [backend/admin/views.py]
  │                 ├── IsStaffOrAdmin.has_permission()
  │                 ├── _parse_bool_param()
  │                 └── _paginate_queryset(..., AdminUserSerializer)
  └── updateAdminUser(userId, payload) [frontend/src/utils/admin.js]
        └── PATCH /api/admin/users/ { user_id, ...flags }
              └── AdminUsersView.patch() / put() → _update_user()
                    ├── IsStaffOrAdmin.has_permission()
                    ├── AdminUserUpdateSerializer [backend/admin/serializers.py]
                    ├── privilege & self-lockout guards
                    ├── record_audit_event() [backend/admin/services.py]
                    └── AdminUserSerializer → success_response()
```

---

## What Changed in This Cycle
- **`backend/admin/serializers.py`**: Added required `user_id = serializers.UUIDField(required=True)` to `AdminUserUpdateSerializer`.
- **`backend/admin/views.py`**: Replaced `admin_users_list` and `admin_user_update` with `AdminUsersView(APIView)` supporting `get`, `patch`, and `put` (sharing `_update_user`) with per-method `@method_decorator(ratelimit(...))`.
- **`backend/admin/urls.py`**: Replaced split `users/` + `users/<uuid:user_id>/` routes with a single `path("users/", AdminUsersView.as_view(), name="admin_users")`.
- **`frontend/src/utils/admin.js`**: Updated `updateAdminUser` to `PATCH /api/admin/users/` with `user_id` in the request body.
- **`backend/admin/tests.py`**: Updated `AdminUsersEndpointTests` to test `GET`, `PATCH`, and `PUT` against `/api/admin/users/` including missing/invalid `user_id` validation.
- **`decisions.md`** & **`docs/flows/006-admin-users-apiview.md`**: Logged decision and execution flow.
