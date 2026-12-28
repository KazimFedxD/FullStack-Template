# Adding New Email Templates

## Overview

This guide explains how to create new email templates for your application. Email templates are rendered with **Jinja2** via `utils.mail.get_template()`, using a centralized `styles.css` stylesheet so all templates share the same dark theme and blue/green gradient styling.

---

## Template Structure

### File Location
All email templates and shared styles live in: `backend/email_templates/`

### Files
- **`styles.css`** — Centralized CSS shared across every email template (DO NOT duplicate shared styles in individual templates).
- **Individual templates** — One complete, standalone `.html` file per email template (e.g., `verify_email.html`).

---

## Step-by-Step Guide

### 1. Add Shared CSS Styles to `styles.css` (If Needed)

If your new template needs reusable styling (e.g., new callout boxes or layout helpers), add it to `backend/email_templates/styles.css`:

```css
/* Add shared styles in backend/email_templates/styles.css */
.your-new-class {
    /* Your styles here */
}
```

**Existing Available Classes:**
- `.storm-texture` — Subtle textured overlay layer
- `.container` — Main glass morphism container
- `.code` — Verification code/token display
- `.info` — Blue-bordered information container
- `.warning` — Red warning box
- `.success` — Green success box
- `.button` — Call-to-action button
- `.link` — Styled link
- `.footer` — Email footer
- `h1` — Gradient heading
- `p` — Paragraph text

---

### 2. Create New Template File

Every email template MUST be a complete HTML5 document that includes `styles.css` inside its `<style>` tag so CSS is inlined for email client compatibility:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{{ title }}</title>
    <style>
{% include "styles.css" %}
    </style>
</head>
<body>
    <div class="storm-texture"></div>
    <div class="container">
        <h1>{{ title }}</h1>
        <p>Your content here...</p>

        <!-- Use existing classes from styles.css -->
        <div class="info">
            <strong>Note:</strong><br>
            Additional information here.
        </div>

        <a href="{{ base_url }}/action" class="button">Take Action</a>

        <div class="footer">
            <p>Best regards,<br>The {{ app_name }} Team</p>
            <p style="margin-top: 16px;">
                <a href="{{ base_url }}" class="link">{{ base_url }}</a>
            </p>
        </div>
    </div>
</body>
</html>
```

**Key Points:**
- ✅ Include full HTML structure (`<!DOCTYPE html>`, `<html lang="en">`, `<head>`, `<body>`, `</html>`)
- ✅ Include shared styles via `{% include "styles.css" %}` inside `<style>`
- ✅ Use Jinja2 variable syntax: `{{ variable_name }}`
- ✅ Use existing CSS classes from `styles.css`
- ✅ Optional template-only CSS can be added right after `{% include "styles.css" %}` inside `<style>`
- ❌ DO NOT link external stylesheets with `<link rel="stylesheet">` (email clients strip or block them)
- ❌ DO NOT duplicate shared CSS from `styles.css`
- ❌ DO NOT use Python `str.format()` single-brace syntax `{variable_name}`

---

### 3. Template Variables & Strictness

`utils.mail.get_template()` configures Jinja2 with:
- **HTML autoescaping** (`select_autoescape(["html", "xml"])`) — dynamic variables are safely escaped to prevent HTML injection, while CSS included from `styles.css` stays unescaped.
- **`StrictUndefined`** — every variable referenced in the template **must** exist in `kwargs` (even if its value is `""` or `None`). Omitting a referenced variable raises `jinja2.UndefinedError`.
- **`None` finalization** — passing `variable=None` renders cleanly as an empty string `""` instead of `"None"`.

**Common Variables:**
- `{{ app_name }}` — Application name (from `APP_NAME` env var)
- `{{ base_url }}` — Frontend URL (from `FRONTEND_URL` / `BASE_URL` env var)
- `{{ name }}` — User's name
- `{{ email }}` — User's email address

**Custom Variables:**
Define any additional variables needed for your template, e.g.:
- `{{ title }}` — Heading and `<title>`
- `{{ code }}` — Verification code
- `{{ button_url }}` / `{{ button_label }}` — CTA button target and label
- `{{ masked_email }}` — Masked destination address
- `{{ security_note }}` — Expiry or security guidance

---

### 4. Example Templates

#### Example 1: Simple Notification
```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Welcome to {{ app_name }}</title>
    <style>
{% include "styles.css" %}
    </style>
</head>
<body>
    <div class="storm-texture"></div>
    <div class="container">
        <h1>Welcome to {{ app_name }}</h1>
        <p>Hi {{ name }},</p>
        <p>Thank you for joining our community!</p>
        <div class="footer">
            <p>Best regards,<br>The {{ app_name }} Team</p>
            <p style="margin-top: 16px;">
                <a href="{{ base_url }}" class="link">{{ base_url }}</a>
            </p>
        </div>
    </div>
</body>
</html>
```

#### Example 2: Verification Code
```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{{ title }}</title>
    <style>
{% include "styles.css" %}
    </style>
</head>
<body>
    <div class="storm-texture"></div>
    <div class="container">
        <h1>{{ title }}</h1>
        <p>{{ intro }}</p>

        <div class="code">{{ code }}</div>

        <div class="info">
            <strong>Security Note:</strong><br>
            {{ security_note }}
        </div>

        <div class="footer">
            <p>Best regards,<br>The {{ app_name }} Team</p>
            <p style="margin-top: 16px;">
                <a href="{{ base_url }}" class="link">{{ base_url }}</a>
            </p>
        </div>
    </div>
</body>
</html>
```

#### Example 3: Action Required
```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Password Reset</title>
    <style>
{% include "styles.css" %}
    </style>
</head>
<body>
    <div class="storm-texture"></div>
    <div class="container">
        <h1>Password Reset</h1>
        <p>Hi {{ name }},</p>
        <p>We received a request to reset your password.</p>

        <a href="{{ reset_url }}" class="button">Reset Password</a>

        <div class="warning">
            <strong>Warning:</strong><br>
            This link expires in 1 hour. If you didn't request this, please ignore this email.
        </div>

        <div class="footer">
            <p>Best regards,<br>The {{ app_name }} Team</p>
            <p style="margin-top: 16px;">
                <a href="{{ base_url }}" class="link">{{ base_url }}</a>
            </p>
        </div>
    </div>
</body>
</html>
```

---

### 5. Using Templates in Backend Code

**Using `get_template()`**

```python
from utils.mail import sendmail, get_template

# Render template with variables (all referenced variables must be provided)
email_html = get_template(
    "your_template_name",  # With or without .html extension
    name="John Doe",
    email="john@example.com",
    code="123456",
    app_name="MyApp",
    base_url="http://localhost",
)

# Send email
sendmail(
    receiver="john@example.com",
    subject="Email Subject",
    html=email_html,
)
```

**How `get_template()` works (`backend/utils/mail.py`):**

```python
EMAIL_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "email_templates"


def _finalize_template_value(value: Any) -> Any:
    return "" if value is None else value


_jinja_env = Environment(
    loader=FileSystemLoader(EMAIL_TEMPLATES_DIR),
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined,
    finalize=_finalize_template_value,
)


def get_template(template_name: str, **kwargs: Any) -> str:
    filename = template_name if template_name.endswith(".html") else f"{template_name}.html"
    template = _jinja_env.get_template(filename)
    return template.render(**kwargs)
```

This function:
1. Resolves `backend/email_templates/` independently of the current working directory.
2. Loads the requested `.html` file via Jinja2 `FileSystemLoader`.
3. Inlines `styles.css` wherever `{% include "styles.css" %}` is used.
4. Renders all `{{ variable }}` placeholders with HTML autoescaping, failing fast on missing variables (`StrictUndefined`) and rendering `None` as `""`.

---

### 6. CSS Styling Guidelines

**CSS Best Practices:**
- ✅ Keep shared styles in `backend/email_templates/styles.css`
- ✅ Use blue/green color scheme (`#3b82f6`, `#10b981`)
- ✅ Maintain glass morphism aesthetic (`backdrop-filter: blur()`) with solid fallbacks
- ✅ Keep consistent border-radius (`8px` for boxes, `16px` for containers)
- ✅ Ensure good contrast for readability
- ❌ Avoid complex animations (most email clients disable them)
- ❌ Don't rely on external fonts (stick to the system font stack)

---

### 7. Email Client Compatibility

**Safe CSS Properties:**
- ✅ `background`, `background-color`
- ✅ `border`, `border-radius`
- ✅ `padding`, `margin`
- ✅ `color`, `font-size`, `font-weight`
- ✅ `text-align`, `line-height`

**Limited Support:**
- ⚠️ `backdrop-filter` (provide a solid/rgba fallback)
- ⚠️ Gradients (provide a solid color fallback)
- ⚠️ Advanced animations (disabled in most email clients)

---

### 8. Testing New Templates

Run the unit test suite from `backend/`:

```bash
cd backend
.venv/bin/python manage.py test utils
```

You can also render a template quickly to inspect the output:

```python
from utils.mail import get_template

html = get_template(
    "your_template_name",
    name="Test User",
    app_name="MyApp",
    base_url="http://localhost",
)
```

---

## Quick Reference

### Available CSS Classes (`styles.css`)
```css
.storm-texture     /* Subtle background texture overlay */
.container         /* Main glass box */
.code              /* Verification code display */
.info              /* Blue information box */
.warning           /* Red warning box */
.success           /* Green success box */
.button            /* Call-to-action button */
.link              /* Styled link */
.footer            /* Email footer */
h1                 /* Gradient heading */
p                  /* Paragraph text */
```

### Template Variable Format
```jinja2
{{ variable_name }}
```

### Color Palette
```css
/* Primary Colors */
Blue: #3b82f6 (rgb(59, 130, 246))
Green: #10b981 (rgb(16, 185, 129))

/* Light Variants */
Light Blue: #60a5fa
Light Green: #34d399

/* Background */
Dark: #020617
Container: rgba(15, 23, 42, 0.5)

/* Text */
Light: #f1f5f9
Gray: #cbd5e1
Muted: #94a3b8
```

---

## Common Mistakes to Avoid

❌ **Don't do this:**
```html
<!-- DON'T write partial HTML fragments or single-brace placeholders -->
    <div class="container">
        <h1>{title}</h1>
    </div>
</body>
</html>
```

❌ **Don't link external CSS:**
```html
<!-- Email clients will not load relative/local stylesheets -->
<link rel="stylesheet" href="styles.css">
```

✅ **Do this instead:**
```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{{ title }}</title>
    <style>
{% include "styles.css" %}
    </style>
</head>
<body>
    <div class="storm-texture"></div>
    <div class="container">
        <h1>{{ title }}</h1>
        <p>{{ message }}</p>
    </div>
</body>
</html>
```

---

## Checklist for New Templates

Before committing a new email template:

- [ ] Complete HTML5 document (`<!DOCTYPE html>` through `</html>`)
- [ ] Shared styles included via `{% include "styles.css" %}` inside `<style>`
- [ ] Reusable custom styles added to `backend/email_templates/styles.css`
- [ ] Template variables use Jinja2 `{{ variable }}` syntax
- [ ] All referenced variables are passed to `get_template()` (even if `""` or `None`)
- [ ] Unit tested with `get_template()`
- [ ] Rendered HTML verified in email clients and links tested

---

## Reference Files
- `backend/email_templates/styles.css` — Centralized shared CSS styles
- `backend/email_templates/verify_email.html` — Example Jinja2 email template
- `backend/utils/mail.py` — Jinja2 template rendering (`get_template`) and SMTP sending (`sendmail`)
