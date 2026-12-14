"""Sensitive identifier types: PAN and Aadhaar are secrets on every model that carries them.

`SecretStr` makes redaction default-deny (learned rule 1): model_dump, model_dump_json,
dict(), repr and str all render a placeholder, and only an explicit `get_secret_value()`
yields the raw value. Models using these types also set `hide_input_in_errors` so a failed
validation never echoes the input.
"""

import re
from typing import Annotated

from pydantic import AfterValidator, SecretStr

_STRICT_PAN = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]")
_STRICT_AADHAAR = re.compile(r"\d{12}")


def _strict(pattern: re.Pattern[str], message: str) -> AfterValidator:
    def check(value: SecretStr) -> SecretStr:
        if not pattern.fullmatch(value.get_secret_value()):
            raise ValueError(message)
        return value

    return AfterValidator(check)


SensitiveId = SecretStr
"""A PAN or Aadhaar as entered; normalised and format-checked by the consuming service."""

StrictPan = Annotated[SecretStr, _strict(_STRICT_PAN, "PAN must be 5 letters, 4 digits, 1 letter")]
StrictAadhaar = Annotated[SecretStr, _strict(_STRICT_AADHAAR, "Aadhaar must be 12 digits")]
