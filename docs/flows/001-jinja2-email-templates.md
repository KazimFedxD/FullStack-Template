# Flow 001 — Jinja2 Email Template Rendering

## Entry Point
- **HTTP API entry points** in `backend/usermanagement/views.py`:
  - `register` (`POST /api/auth/register/`)
  - `request_verification` (`POST /api/auth/verify/request/`)
  - `request_password_reset` (`POST /api/auth/password/reset/request/`)
  - `request_password_change` (`POST /api/auth/password/change/request/`)
  - `request_account_delete` (`POST /api/auth/account/delete/request/`)
- **Direct utility entry point**: `backend/utils/mail.py::get_template(template_name: str, **kwargs: Any) -> str` (also re-exported from `backend/utils/__init__.py`).

---

## Execution Order (Entry → Outcome)

1. `usermanagement.views.<auth_endpoint>(request)`
   - Validates request input and resolves the target `AuthAcc` user.
   - Calls `_send_verification_email(user, reason)`.
2. `usermanagement.views._send_verification_email(user, reason)`
   - Looks up copy strings in `VERIFICATION_COPY[reason]`.
   - Calls `usermanagement.services.issue_verification_token(user, reason)` to generate and cache the verification code.
   - Calls `_build_verification_url(user.email, reason, token)` to construct the frontend verification link.
   - Calls `usermanagement.services.mask_email(user.email)` to produce the masked email address.
   - Calls `utils.mail.get_template("verify_email", app_name=..., email=..., code=..., base_url=..., title=..., intro=..., button_label=..., button_url=..., security_note=..., masked_email=...)`.
3. `utils.mail.get_template(template_name, **kwargs)`
   - Normalizes `template_name` to `<template_name>.html` (unless it already ends with `.html`).
   - Calls `_jinja_env.get_template(filename)`:
     - `FileSystemLoader(EMAIL_TEMPLATES_DIR)` resolves `<repo>/backend/email_templates/<filename>` independently of process CWD and rejects traversal paths outside `email_templates/`.
   - Calls `template.render(**kwargs)`:
     - Evaluates `backend/email_templates/verify_email.html`.
     - Executes `{% include "styles.css" %}` inside `<style>`, inlining `backend/email_templates/styles.css` without HTML-escaping CSS syntax (since `.css` is excluded from `select_autoescape(["html", "xml"])`).
     - Substitutes `{{ variable }}` expressions with HTML autoescaping enabled.
     - Enforces variable presence via `StrictUndefined` (raises `jinja2.UndefinedError` if a referenced variable is omitted from `kwargs`).
     - Passes each resolved value through `_finalize_template_value(value)` so explicit `None` renders as `""` instead of `"None"`.
   - Returns the rendered HTML string.
4. `utils.mail.sendmail(receiver, subject, html)`
   - Validates recipient via `email_validator.validate_email`.
   - Wraps the rendered HTML in `MIMEMultipart("alternative")` / `MIMEText(html, "html")`.
   - Connects via `smtplib.SMTP_SSL(EMAIL_HOST, EMAIL_PORT)`, logs in, sends the email, and returns `True` (or `False` on error).
5. `usermanagement.views._send_verification_email`
   - Raises `ValueError` if `sendmail` returns `False`, otherwise logs success and returns the token to the calling view.

---

## Call Graph

```text
usermanagement.views.<auth_endpoint>
  └── usermanagement.views._send_verification_email
        ├── usermanagement.services.issue_verification_token
        ├── usermanagement.views._build_verification_url
        ├── usermanagement.services.mask_email
        ├── utils.mail.get_template
        │     ├── _jinja_env.get_template  (FileSystemLoader → backend/email_templates/)
        │     └── Template.render
        │           ├── {% include "styles.css" %}  (backend/email_templates/styles.css)
        │           ├── StrictUndefined             (enforces variable presence in kwargs)
        │           ├── _finalize_template_value    (converts explicit None → "")
        │           └── select_autoescape           (HTML-escapes .html template variables)
        └── utils.mail.sendmail
              ├── email_validator.validate_email
              └── smtplib.SMTP_SSL.sendmail
```

---

## What Changed in This Cycle

- **`backend/utils/mail.py`**: Replaced raw file reads (`email_templates/base.html` + `email_templates/{template_name}.html`) and `str.format(**kwargs)` concatenation in `get_template()` with a module-level Jinja2 `Environment` (`FileSystemLoader` rooted at `Path(__file__).resolve().parent.parent / "email_templates"`, `select_autoescape(["html", "xml"])`, `StrictUndefined`, and `_finalize_template_value`).
- **`backend/email_templates/base.html`** *(deleted)*: Removed the incomplete HTML base fragment.
- **`backend/email_templates/styles.css`** *(new)*: Centralized shared email CSS extracted from `base.html`, removing leftover `.weather-icon`, `.temperature`, and unclosed `.weather-condition` rules.
- **`backend/email_templates/verify_email.html`**: Converted to a complete HTML5 Jinja2 template including `styles.css` via `{% include "styles.css" %}`, fixed the duplicate nested `<div class="container">`, and migrated `{var}` placeholders to `{{ var }}`.
- **`backend/requirements.txt`**: Added `jinja2==3.1.6` and `markupsafe==3.0.4` to match `backend/pyproject.toml` / `backend/uv.lock` for Docker builds.
- **`backend/utils/tests.py`** *(new)*: Added 7 unit tests covering template rendering, CSS inlining, autoescaping, `StrictUndefined`, explicit `None`/`""` handling, missing/traversal templates, and CWD independence.
- **`.github/instructions/adding_email_templates.instructions.md`** & **`.github/setup.md`**: Updated documentation to reflect the Jinja2 + centralized `styles.css` standard.
- **`decisions.md`** & **`docs/flows/001-jinja2-email-templates.md`**: Recorded the architectural decision and execution flow.
