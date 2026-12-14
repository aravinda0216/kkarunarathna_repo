"""PAN / Aadhaar masking and PII scrubbing (NFR-03, SM-08)."""

import math
import re
from decimal import Decimal
from typing import Any

PAN_PATTERN = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]")
_PAN_ANY_CASE = re.compile(r"[A-Za-z]{5}[0-9]{4}[A-Za-z]")
AADHAAR_PATTERN = re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")
DROPPED_KEYS = frozenset({"pan", "aadhaar", "file_content"})
UNPRINTABLE = "<unprintable>"


def mask_pan(pan: str) -> str:
    """'ABCDE1234F' -> 'XXXXX1234X'."""
    if not PAN_PATTERN.fullmatch(pan):
        raise ValueError("Not a valid PAN")
    return f"XXXXX{pan[5:9]}X"


def mask_aadhaar(aadhaar: str) -> str:
    """'123456789012' -> 'XXXX XXXX 9012'."""
    digits = aadhaar.replace(" ", "").replace("-", "")
    if len(digits) != 12 or not digits.isdigit():
        raise ValueError("Not a valid Aadhaar number")
    return f"XXXX XXXX {digits[8:]}"


def redact_text(text: str) -> str:
    """Replace every PAN / Aadhaar match in free text with its masked form."""
    text = _PAN_ANY_CASE.sub(lambda m: mask_pan(m.group().upper()), text)
    return AADHAAR_PATTERN.sub(lambda m: mask_aadhaar(m.group()), text)


def stringify(value: Any) -> str:
    """str() that never raises; '<unprintable>' when the value cannot be rendered."""
    try:
        return str(value)
    except Exception:
        return UNPRINTABLE


def _non_finite(value: Any) -> str | None:
    """JSON-safe name for NaN / +-Infinity floats and Decimals, else None."""
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if math.isnan(value) else ("Infinity" if value > 0 else "-Infinity")
    if isinstance(value, Decimal) and not value.is_finite():
        return "NaN" if value.is_nan() else ("Infinity" if value > 0 else "-Infinity")
    return None


def _mask_key(key: Any) -> Any:
    """Dict keys: str and plain int stay JSON-encodable; anything else becomes a masked str."""
    if isinstance(key, str):
        return redact_text(key)
    if type(key) is int:
        return _mask_scalar(key)
    return redact_text(_non_finite(key) or stringify(key))


def _mask_scalar(value: Any) -> Any:
    """Redact any non-container value via its text form; keep it unchanged if clean."""
    non_finite = _non_finite(value)
    if non_finite is not None:
        return non_finite
    # int/float subclasses are serialised by json via int.__repr__/float.__repr__, not __str__.
    if isinstance(value, int):
        text = int.__repr__(value)
    elif isinstance(value, float):
        text = float.__repr__(value)
    else:
        text = stringify(value)
    if text == UNPRINTABLE:
        return UNPRINTABLE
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
            masked = {_mask_key(key): item for key, item in value.items()}
            return {
                key: _mask(item, path)
                for key, item in masked.items()
                if stringify(key).lower() not in DROPPED_KEYS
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
    try:
        return _mask(value, frozenset())
    except RecursionError:
        return "<too deep>"
