"""PAN / Aadhaar masking and PII scrubbing (NFR-03, SM-08)."""

import re
from typing import Any

PAN_PATTERN = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]")
AADHAAR_PATTERN = re.compile(r"(?<!\d)\d{4} ?\d{4} ?\d{4}(?!\d)")
DROPPED_KEYS = frozenset({"pan", "aadhaar", "file_content"})


def mask_pan(pan: str) -> str:
    """'ABCDE1234F' -> 'XXXXX1234X'."""
    if not PAN_PATTERN.fullmatch(pan):
        raise ValueError("Not a valid PAN")
    return f"XXXXX{pan[5:9]}X"


def mask_aadhaar(aadhaar: str) -> str:
    """'123456789012' -> 'XXXX XXXX 9012'."""
    digits = aadhaar.replace(" ", "")
    if len(digits) != 12 or not digits.isdigit():
        raise ValueError("Not a valid Aadhaar number")
    return f"XXXX XXXX {digits[8:]}"


def redact_text(text: str) -> str:
    """Replace every PAN / Aadhaar match in free text with its masked form."""
    text = PAN_PATTERN.sub(lambda m: mask_pan(m.group()), text)
    return AADHAAR_PATTERN.sub(lambda m: mask_aadhaar(m.group()), text)


def _stringify(value: Any) -> str | None:
    """str() that never raises; None when the value cannot be rendered."""
    try:
        return str(value)
    except Exception:
        return None


def _mask_scalar(value: Any) -> Any:
    """Redact any non-container value via its text form; keep it unchanged if clean."""
    text = _stringify(value)
    if text is None:
        return "<unprintable>"
    redacted = redact_text(text)
    return value if redacted == text else redacted


def _mask(value: Any, path: frozenset[int]) -> Any:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, bytes | bytearray):
        return redact_text(bytes(value).decode("utf-8", errors="replace"))
    if isinstance(value, dict | list | tuple | set | frozenset):
        if id(value) in path:
            return "<recursive>"
        path = path | {id(value)}
        if isinstance(value, dict):
            return {
                _mask_scalar(key) if not isinstance(key, str) else redact_text(key): _mask(
                    item, path
                )
                for key, item in value.items()
                if str(key).lower() not in DROPPED_KEYS
            }
        return [_mask(item, path) for item in value]
    return _mask_scalar(value)


def mask_pii(value: Any) -> Any:
    """Redact PII in any value, dropping forbidden keys.

    Only None and bool pass through untouched. Strings and bytes are redacted;
    containers recurse (dict keys included) with cycle protection; every other value
    is judged by its str() form and returned unchanged only when that text is clean,
    so legitimate numbers stay numeric. Never raises.
    """
    return _mask(value, frozenset())
