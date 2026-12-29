# Flow 005 — Frontend Admin Console & Admin User Management

## Entry Points
- **Live Admin Check (Navbar & Polling):** `frontend/src/contexts/AuthContext.jsx` → `frontend/src/utils/auth.js::checkIsAdmin()` → `GET /api/is_admin/` (`backend/api/views/general.py::is_admin`).
- **Taskbar Link:** `frontend/src/components/TopNav.jsx` renders the `Admin` link to `/admin` strictly when `useAuth().isAdmin === true`.
- **Admin Route Guard:** `GET /admin`, `/admin/users`, `/admin/logs` → `frontend/src/App.jsx` → `frontend/src/components/AdminRoute.jsx`.
- **Admin Users API:** `GET /api/admin/users/` → `backend/admin/views.py::admin_users_list`; `PATCH /api/admin/users/<uuid:user_id>/` → `backend/admin/views.py::admin_user_update`.
- **Admin Audit Logs API:** `GET /api/admin/audit-logs/` → `backend/admin/views.py::audit_logs_list`.

---

## Execution Order (Entry → Outcome)

### 1. Live `is_admin` Verification & Taskbar Rendering
1. `AuthProvider` mounts and authenticates via `checkAuth()`.
2. Whenever `isAuthenticated` is `true`, `AuthProvider` runs `refreshAdminStatus()` immediately, schedules a 30-second polling interval, and attaches `window` `focus` and `document` `visibilitychange` listeners.
3. `refreshAdminStatus()` uses a monotonic sequence ref (`adminCheckSeqRef`) and calls `checkIsAdmin()` → `apiGet('/api/is_admin/', { requireAuth: true, skipRetry: true })`.
4. `backend/api/views/general.py::is_admin` checks `request.user.is_staff or request.user.is_superuser` and returns `data.is_admin`.
5. `TopNav` reads `isAdmin` from `useAuth()` and renders the `Admin` pill link exclusively when `isAdmin === true`. On logout or any `false`/error response, `isAdmin` resets to `false` immediately.

### 2. Guarded `/admin` Navigation & Sidebar Workspace
1. Navigating to `/admin`, `/admin/users`, or `/admin/logs` enters `AdminRoute`.
2. `AdminRoute` waits for session loading; unauthenticated users are redirected to `/login`.
3. `AdminRoute` invokes `refreshAdminStatus()` against `GET /api/is_admin/`. If `false` (on initial entry or later via background polling), it displays a warning toast and redirects to `/`.
4. Verified admins see `AdminLayout` (`TopNav` + left sidebar with `Models -> Users` and `Monitoring -> Audit Logs` + `<Outlet />`).

### 3. Users Tab (`/admin` & `/admin/users`)
1. `AdminUsersTab` calls `fetchAdminUsers({ page, page_size, search, ...filter })` → `GET /api/admin/users/`.
2. `admin_users_list` authorizes via `IsStaffOrAdmin`, applies `search` (`username`/`email` icontains) and optional boolean filters (`verified`, `is_staff`, `is_superuser`, `is_active`), and paginates via `_paginate_queryset(..., AdminUserSerializer)` (never exposing `password`).
3. Toggling a flag calls `updateAdminUser(userId, { [field]: nextValue })` → `PATCH /api/admin/users/<user_id>/`.
4. `admin_user_update` validates via `AdminUserUpdateSerializer`, enforces superuser-only role changes and self-lockout prevention, saves changed fields, logs a `WARNING` to `security`, records an `AuditLog` entry (`PROFILE_UPDATED` with `metadata.admin_action=True`), and returns the updated `AdminUserSerializer` payload.
5. `AdminUsersTab` updates the row in place and displays a toast via `MessageContext`.

### 4. Audit Logs Tab (`/admin/logs`)
1. `AdminLogsTab` calls `fetchAuditLogs({ page, page_size, event_type, outcome, ip_address, user_id })` → `GET /api/admin/audit-logs/`.
2. `audit_logs_list` filters and paginates via `_paginate_queryset(..., AuditLogSerializer)`.
3. `AdminLogsTab` renders timestamp, event type, outcome pill, masked actor, IP, path, expandable row metadata JSON, and pagination controls.

---

## Call Graph

```text
AuthProvider [frontend/src/contexts/AuthContext.jsx]
  └── refreshAdminStatus() → checkIsAdmin() [frontend/src/utils/auth.js]
        └── GET /api/is_admin/ → is_admin() [backend/api/views/general.py]

TopNav [frontend/src/components/TopNav.jsx] (used by HomePage, AuthPageShell, AdminLayout)
  └── renders /admin link iff useAuth().isAdmin === true

/admin, /admin/users, /admin/logs [frontend/src/App.jsx]
  └── AdminRoute [frontend/src/components/AdminRoute.jsx]
        ├── refreshAdminStatus() (live check on mount & tab navigation)
        └── AdminLayout [frontend/src/pages/admin/AdminLayout.jsx]
              ├── AdminUsersTab [frontend/src/pages/admin/AdminUsersTab.jsx]
              │     ├── fetchAdminUsers() → GET /api/admin/users/
              │     │     └── admin_users_list() → _paginate_queryset() → AdminUserSerializer
              │     └── updateAdminUser() → PATCH /api/admin/users/<id>/
              │           └── admin_user_update() → AdminUserUpdateSerializer
              │                 ├── privilege & self-lockout guards
              │                 └── record_audit_event() → AuditLog
              └── AdminLogsTab [frontend/src/pages/admin/AdminLogsTab.jsx]
                    └── fetchAuditLogs() → GET /api/admin/audit-logs/
                          └── audit_logs_list() → _paginate_queryset() → AuditLogSerializer
```

---

## What Changed in This Cycle
- **`backend/admin/serializers.py`**: Added `AdminUserSerializer` (omitting `password`) and `AdminUserUpdateSerializer`.
- **`backend/admin/views.py`**: Extracted shared `_paginate_queryset()` helper and `_parse_bool_param()`, updated `audit_logs_list` to reuse `_paginate_queryset()`, and added `admin_users_list` and `admin_user_update` with privilege escalation guards, self-lockout protection, and audit logging.
- **`backend/admin/urls.py`**: Added `users/` and `users/<uuid:user_id>/` routes.
- **`backend/admin/tests.py`**: Added `AdminUsersEndpointTests` covering authz, pagination, filtering, password omission, privilege escalation blocks, self-lockout protection, and audit recording.
- **`frontend/src/utils/auth.js`** & **`frontend/src/utils/admin.js`**: Added `checkIsAdmin()` and admin API wrappers (`fetchAdminUsers`, `updateAdminUser`, `fetchAuditLogs`).
- **`frontend/src/contexts/AuthContext.jsx`**: Added live `/api/is_admin/` state and 30s/focus/visibility polling with sequence-safe state resets.
- **`frontend/src/components/TopNav.jsx`**, **`HomePage.jsx`**, **`AuthPageShell.jsx`**: Extracted shared taskbar showing `Admin` exclusively when `isAdmin === true`.
- **`frontend/src/components/AdminRoute.jsx`**, **`frontend/src/pages/admin/`** (`AdminLayout.jsx`, `AdminUsersTab.jsx`, `AdminLogsTab.jsx`), **`frontend/src/App.jsx`**: Implemented guarded `/admin`, `/admin/users`, and `/admin/logs` pages.
- **`decisions.md`** & **`docs/flows/005-admin-dashboard-and-user-management.md`**: Logged decision and execution flow.
