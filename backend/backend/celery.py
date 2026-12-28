from __future__ import annotations

import logging
import logging.config
import os
import threading
import time
from typing import Any

from celery import Celery
from celery.signals import setup_logging, task_failure, task_postrun, task_prerun, task_retry

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")

app = Celery("backend")

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Load task modules from all registered Django apps.
app.autodiscover_tasks()

logger = logging.getLogger("celery")

_task_start_lock = threading.Lock()
_task_start_times: dict[str, float] = {}


@setup_logging.connect
def configure_celery_logging(**kwargs: Any) -> None:
    """Configure Celery worker/beat logging from Django's LOGGING dict."""
    from django.conf import settings

    logging.config.dictConfig(settings.LOGGING)


@task_prerun.connect
def log_task_prerun(task_id: str | None = None, task: Any = None, **kwargs: Any) -> None:
    task_name = getattr(task, "name", "unknown")
    if task_id:
        with _task_start_lock:
            _task_start_times[task_id] = time.monotonic()
    logger.debug("Task started: %s [%s]", task_name, task_id)


@task_postrun.connect
def log_task_postrun(
    task_id: str | None = None,
    task: Any = None,
    state: str | None = None,
    **kwargs: Any,
) -> None:
    task_name = getattr(task, "name", "unknown")
    start_time: float | None = None
    if task_id:
        with _task_start_lock:
            start_time = _task_start_times.pop(task_id, None)

    duration_ms = round((time.monotonic() - start_time) * 1000, 2) if start_time is not None else None
    duration_part = f" duration_ms={duration_ms}" if duration_ms is not None else ""
    logger.info("Task finished: %s [%s] state=%s%s", task_name, task_id, state, duration_part)


@task_retry.connect
def log_task_retry(
    request: Any = None,
    reason: Any = None,
    sender: Any = None,
    **kwargs: Any,
) -> None:
    task_name = getattr(sender, "name", "unknown")
    task_id = getattr(request, "id", None)
    logger.warning("Task retrying: %s [%s] reason=%s", task_name, task_id, reason)


@task_failure.connect
def log_task_failure(
    task_id: str | None = None,
    exception: BaseException | None = None,
    traceback: Any = None,
    sender: Any = None,
    **kwargs: Any,
) -> None:
    task_name = getattr(sender, "name", "unknown")
    if task_id:
        with _task_start_lock:
            _task_start_times.pop(task_id, None)

    exc_info = (type(exception), exception, traceback) if exception is not None else False
    logger.error(
        "Task failed: %s [%s]: %s",
        task_name,
        task_id,
        exception,
        exc_info=exc_info,
    )


@app.task(bind=True)
def debug_task(self):
    logger.debug("Debug task request: %r", self.request)
