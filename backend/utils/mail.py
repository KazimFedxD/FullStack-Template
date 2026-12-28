from __future__ import annotations

import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from email_validator import EmailNotValidError, validate_email
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from utils.sanitizer import mask_email

logger = logging.getLogger("utils")

load_dotenv()

EMAIL_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "email_templates"


def _finalize_template_value(value: Any) -> Any:
    return "" if value is None else value


_jinja_env = Environment(
    loader=FileSystemLoader(EMAIL_TEMPLATES_DIR),
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined,
    finalize=_finalize_template_value,
)


SENDER = os.getenv("EMAIL")
S_PASS = os.getenv("EMAIL_PASS")
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", 465))


def sendmail(receiver: str, subject: str, html: str) -> bool:
    """Send an email using SMTP.

    Args:
        receiver: Email address of the recipient
        subject: Subject of the email
        html: HTML content of the email

    Returns:
        bool: True if email sent successfully, False otherwise
    """
    if not SENDER or not S_PASS:
        logger.error("Email send attempted but EMAIL/EMAIL_PASS are not configured")
        raise ValueError("Email and Password not set in .env file")
    try:
        v = validate_email(receiver)
        receiver = v.email
    except EmailNotValidError as e:
        logger.warning("Cannot send email to invalid address %s: %s", mask_email(receiver), e)
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SENDER
        msg["To"] = receiver

        part = MIMEText(html, "html")
        msg.attach(part)

        with smtplib.SMTP_SSL(EMAIL_HOST, EMAIL_PORT) as smtp:
            smtp.login(SENDER, S_PASS)
            smtp.sendmail(SENDER, receiver, msg.as_string())
            smtp.quit()
        logger.info("Email sent to %s (subject=%r)", mask_email(receiver), subject)
        return True
    except Exception:
        logger.exception("Failed to send email to %s (subject=%r)", mask_email(receiver), subject)
        return False


def get_template(template_name: str, **kwargs: Any) -> str:
    """Render a Jinja2 HTML email template with the provided context.

    Args:
        template_name: Name of the template file in email_templates/ (with or without .html)
        **kwargs: Variables to populate in the template (all referenced variables must exist)

    Returns:
        str: Rendered HTML template
    """
    filename = template_name if template_name.endswith(".html") else f"{template_name}.html"
    template = _jinja_env.get_template(filename)
    return template.render(**kwargs)
