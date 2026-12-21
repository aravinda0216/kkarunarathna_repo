"""Static platform constants (id prefixes, upload content types, pagination defaults)."""

from typing import Final

ID_PREFIXES: Final[tuple[str, ...]] = ("APP", "DOC", "DEC", "LN", "INS", "IPY", "DSB")
# content type -> (allowed filename extensions, leading magic bytes) (VULN-003)
UPLOAD_SIGNATURES: Final[dict[str, tuple[tuple[str, ...], bytes]]] = {
    "application/pdf": ((".pdf",), b"%PDF-"),
    "image/jpeg": ((".jpg", ".jpeg"), b"\xff\xd8\xff"),
    "image/png": ((".png",), b"\x89PNG\r\n\x1a\n"),
}
ALLOWED_UPLOAD_CONTENT_TYPES: Final[frozenset[str]] = frozenset(UPLOAD_SIGNATURES)
DEFAULT_PAGE_LIMIT: Final[int] = 50
MAX_PAGE_LIMIT: Final[int] = 200
