"""Single-line JSON logging with correlation id and PII redaction."""

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from src.config.context import correlation_id_var
from src.config.masking import DROPPED_KEYS, mask_pii, redact_text
from src.config.settings import Settings

_STANDARD_ATTRS = frozenset(logging.LogRecord("", 0, "", 0, "", None, None).__dict__.keys()) | {
    "message",
    "asctime",
    "taskName",
}
_HANDLER_MARKER = "_truelend_handler"


class PiiRedactionFilter(logging.Filter):
    """Redacts PAN/Aadhaar from the message and extras; drops pan/aadhaar/file_content."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact_text(record.getMessage())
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
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": correlation_id_var.get(),
        }
        for key, value in record.__dict__.items():
            if key not in _STANDARD_ATTRS and key not in payload:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))
        # Last line of defence: anything stringified via default=str is re-scanned.
        rendered: Any = json.loads(json.dumps(payload, default=str))
        return json.dumps(mask_pii(rendered))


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
