"""
Logging configuration for the application.
Centralizes all logging settings for easy management.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

# Build paths
BASE_DIR = Path(__file__).resolve().parent.parent

# Debug mode default (settings.py passes its explicit DEBUG value via build_logging_config)
DEBUG = os.getenv("DEBUG", "True").lower() == "true"


def build_logging_config(
    base_dir: Path | str | None = None,
    debug: bool | None = None,
) -> dict[str, Any]:
    """Build Django's LOGGING dict with rotating file handlers under <base_dir>/logs/."""
    resolved_base_dir = Path(base_dir) if base_dir is not None else BASE_DIR
    resolved_debug = DEBUG if debug is None else bool(debug)

    logs_dir = resolved_base_dir / "logs"
    os.makedirs(logs_dir, exist_ok=True)

    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "verbose": {
                "format": "{levelname} {asctime} [{name}] {module}.{funcName}:{lineno} {message}",
                "style": "{",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
            "json": {
                "()": "pythonjsonlogger.json.JsonFormatter",
                "format": "%(asctime)s %(name)s %(levelname)s %(message)s %(pathname)s %(lineno)d %(funcName)s",
            },
            "simple": {
                "format": "{levelname} {message}",
                "style": "{",
            },
        },
        "filters": {
            "require_debug_true": {
                "()": "django.utils.log.RequireDebugTrue",
            },
            "require_debug_false": {
                "()": "django.utils.log.RequireDebugFalse",
            },
        },
        "handlers": {
            "console": {
                "level": "DEBUG" if resolved_debug else "INFO",
                "class": "logging.StreamHandler",
                "formatter": "verbose",
            },
            "file": {
                "level": "INFO",
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(logs_dir / "django.log"),
                "maxBytes": 1024 * 1024 * 15,  # 15MB
                "backupCount": 10,
                "encoding": "utf-8",
                "delay": True,
                "formatter": "verbose",
            },
            "error_file": {
                "level": "ERROR",
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(logs_dir / "errors.log"),
                "maxBytes": 1024 * 1024 * 10,  # 10MB
                "backupCount": 10,
                "encoding": "utf-8",
                "delay": True,
                "formatter": "json",
            },
            "security_file": {
                "level": "WARNING",
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(logs_dir / "security.log"),
                "maxBytes": 1024 * 1024 * 5,  # 5MB
                "backupCount": 5,
                "encoding": "utf-8",
                "delay": True,
                "formatter": "json",
            },
            "api_file": {
                "level": "INFO",
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(logs_dir / "api.log"),
                "maxBytes": 1024 * 1024 * 10,  # 10MB
                "backupCount": 10,
                "encoding": "utf-8",
                "delay": True,
                "formatter": "json",
            },
            "celery_file": {
                "level": "INFO",
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(logs_dir / "celery.log"),
                "maxBytes": 1024 * 1024 * 10,  # 10MB
                "backupCount": 5,
                "encoding": "utf-8",
                "delay": True,
                "formatter": "verbose",
            },
            "db_file": {
                "level": "DEBUG",
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(logs_dir / "database.log"),
                "maxBytes": 1024 * 1024 * 20,  # 20MB
                "backupCount": 3,
                "encoding": "utf-8",
                "delay": True,
                "formatter": "verbose",
                "filters": ["require_debug_true"],  # Only in DEBUG mode
            },
        },
        "root": {
            "handlers": ["console", "file", "error_file"],
            "level": "WARNING",
        },
        "loggers": {
            "django": {
                "handlers": ["console", "file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
            "django.request": {
                "handlers": ["console", "file", "error_file"],
                "level": "ERROR",
                "propagate": False,
            },
            "django.security": {
                "handlers": ["console", "file", "security_file", "error_file"],
                "level": "WARNING",
                "propagate": False,
            },
            "django.db.backends": {
                "handlers": ["db_file"] if resolved_debug else [],
                "level": "DEBUG" if resolved_debug else "WARNING",
                "propagate": False,
            },
            "security": {
                "handlers": ["console", "file", "security_file", "error_file"],
                "level": "WARNING",
                "propagate": False,
            },
            "usermanagement": {
                "handlers": ["console", "file", "security_file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
            "admin": {
                "handlers": ["console", "file", "security_file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
            "api": {
                "handlers": ["console", "file", "api_file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
            "api.requests": {
                "handlers": ["console", "file", "api_file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
            "celery": {
                "handlers": ["console", "celery_file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
            "utils": {
                "handlers": ["console", "file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
            "backend": {
                "handlers": ["console", "file", "error_file"],
                "level": "INFO",
                "propagate": False,
            },
        },
    }


LOGS_DIR = str(BASE_DIR / "logs")
LOGGING = build_logging_config(BASE_DIR, DEBUG)
