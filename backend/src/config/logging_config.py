"""Single-line JSON logging with correlation id and PII redaction."""

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from src.config.context import correlation_id_var
from src.config.masking import DROPPED_KEYS, mask_pii, redact_text, stringify
from src.config.settings import Settings

_STANDARD_ATTRS = frozenset(logging.LogRecord("", 0, "", 0, "", None, None).__dict__.keys()) | {
    "message",
    "asctime",
    "taskName",
}
_HANDLER_MARKER = "_truelend_handler"


def _safe_message(record: logging.LogRecord) -> str:
    """Rendered message; falls back to the raw msg when %-formatting itself fails."""
    try:
        return record.getMessage()
    except Exception:
        return stringify(record.msg)


def _default(value: Any) -> str:
    """json.dumps fallback for unknown objects: never raises, always re-scanned."""
    return redact_text(stringify(value))


class PiiRedactionFilter(logging.Filter):
    """Redacts PAN/Aadhaar from the message and extras; drops pan/aadhaar/file_content."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_text(_safe_message(record))
        record.args = None
        for key in list(record.__dict__):
            if key in _STANDARD_ATTRS:
                continue
            if key.lower() in DROPPED_KEYS:
                del record.__dict__[key]
            else:
                record.__dict__[key] = mask_pii(record.__dict__[key])
        return True


class JsonFormatter(logging.Formatter):
    """Formats each record as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        base: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(_safe_message(record)),
            "correlation_id": correlation_id_var.get(),
        }
        try:
            payload = dict(base)
            for key, value in record.__dict__.items():
                if key not in _STANDARD_ATTRS and key not in payload:
                    payload[key] = value
            if record.exc_info:
                payload["exception"] = redact_text(self.formatException(record.exc_info))
            # mask_pii makes floats/keys JSON-safe; _default re-scans anything else str()-ed.
            return json.dumps(mask_pii(payload), default=_default, allow_nan=False)
        except Exception:
            base["error"] = "log_render_failed"
            return json.dumps(base, default=_default, allow_nan=False)


def _route_server_loggers() -> None:
    """Send uvicorn's lifecycle records through the root JSON handler; mute its access log.

    uvicorn installs plain-text handlers on its own loggers, which would bypass redaction
    and strict JSON. The access log prints the raw query string, so request logging is done
    by the API middleware (method, route template, status, duration) instead.
    """
    for name in ("uvicorn", "uvicorn.error"):
        server_logger = logging.getLogger(name)
        server_logger.handlers.clear()
        server_logger.propagate = True
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.handlers.clear()
    access_logger.propagate = False
    access_logger.disabled = True


def configure_logging(settings: Settings | None = None) -> None:
    """Install one JSON stdout handler (with PII filter) on the root logger."""
    settings = settings or Settings()
    root = logging.getLogger()
    for existing in [h for h in root.handlers if getattr(h, _HANDLER_MARKER, False)]:
        root.removeHandler(existing)
    handler = logging.StreamHandler(sys.stdout)
    setattr(handler, _HANDLER_MARKER, True)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(PiiRedactionFilter())
    root.addHandler(handler)
    root.setLevel(settings.log_level)
    _route_server_loggers()
