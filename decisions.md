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
