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
