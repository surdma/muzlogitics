import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

IS_VERCEL = bool(os.environ.get("VERCEL"))
LOG_DIR = Path("/tmp/logs") if IS_VERCEL else BASE_DIR / "logs"

FILE_LOGGING_ENABLED = False
if not IS_VERCEL:
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        FILE_LOGGING_ENABLED = True
    except OSError:
        FILE_LOGGING_ENABLED = False

_HANDLERS = {
    "console": {
        "level": "INFO" if IS_VERCEL else "DEBUG",
        "class": "logging.StreamHandler",
        "formatter": "simple",
    },
    "mail_admins": {
        "level": "ERROR",
        "class": "django.utils.log.AdminEmailHandler",
        "filters": ["require_debug_false"],  # Prod only
        "formatter": "verbose",
    },
}

if not IS_VERCEL:
    _HANDLERS["console"]["filters"] = ["require_debug_true"]  # Dev only

if FILE_LOGGING_ENABLED:
    _HANDLERS["file"] = {
        "level": "INFO",
        "filters": ["require_debug_false"],  # Prod only
        "class": "logging.handlers.RotatingFileHandler",
        "filename": os.path.join(LOG_DIR, "app.log"),
        "maxBytes": 1024 * 1024 * 5,  # 5MB per file
        "backupCount": 5,
        "formatter": "verbose",
    }

_ACTIVE_HANDLERS = ["console", "file"] if FILE_LOGGING_ENABLED else ["console"]
_REQUEST_HANDLERS = ["mail_admins", "file"] if FILE_LOGGING_ENABLED else ["console"]

CUSTOM_LOGGER = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {process:d} {thread:d} {message}",
            "style": "{",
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
    "handlers": _HANDLERS,
    "root": {
        "handlers": _ACTIVE_HANDLERS,
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": _ACTIVE_HANDLERS,
            "level": "INFO",
            "propagate": True,
        },
        "django.request": {
            "handlers": _REQUEST_HANDLERS,
            "level": "ERROR",
            "propagate": False,
        },
    },
}
