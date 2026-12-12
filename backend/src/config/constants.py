"""Static platform constants (id prefixes, upload content types, pagination defaults)."""

from typing import Final

ID_PREFIXES: Final[tuple[str, ...]] = ("APP", "DOC", "DEC", "LN", "INS", "IPY", "DSB")
ALLOWED_UPLOAD_CONTENT_TYPES: Final[frozenset[str]] = frozenset(
    {"application/pdf", "image/jpeg", "image/png"}
)
DEFAULT_PAGE_LIMIT: Final[int] = 50
MAX_PAGE_LIMIT: Final[int] = 200
