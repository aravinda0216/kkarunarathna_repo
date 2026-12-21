"""Maps domain, HTTP and validation errors onto the {code, message, details} envelope.

Error bodies never echo request input and run every message through the PII redactor
(system-design 3.3). Unhandled exceptions are turned into a generic 500 by
`UnhandledErrorMiddleware`, not here, so the response keeps its correlation id.
"""

import re
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.api.schemas.common import ErrorBody, ErrorCode
from src.config.masking import mask_pii, redact_text
from src.types.errors import (
    DomainError,
    ForbiddenError,
    InvalidStateTransitionError,
    NotFoundError,
    PolicyViolationError,
    ValidationError,
)

INTERNAL_MESSAGE = "An unexpected error occurred"
_DOMAIN_STATUS: dict[type[DomainError], tuple[int, ErrorCode]] = {
    PolicyViolationError: (422, ErrorCode.POLICY_VIOLATION),
    NotFoundError: (404, ErrorCode.NOT_FOUND),
    ForbiddenError: (403, ErrorCode.FORBIDDEN),
    ValidationError: (422, ErrorCode.VALIDATION_ERROR),
    InvalidStateTransitionError: (409, ErrorCode.INVALID_STATE),
}
_HTTP_CODES: dict[int, ErrorCode] = {
    401: ErrorCode.UNAUTHENTICATED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    429: ErrorCode.RATE_LIMITED,
}
_HTTP_MESSAGES: dict[int, str] = {
    401: "Authentication required",
    403: "Operation not permitted",
    404: "Resource not found",
    405: "Method not allowed",
    429: "Too many requests",
}
_GENERIC_HTTP_MESSAGE = "Request could not be processed"

_SAFE_KEY = re.compile(r"[A-Za-z_]{1,64}")


def error_response(
    status: int,
    code: ErrorCode,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorBody(code=code, message=redact_text(message), details=details or {})
    return JSONResponse(body.model_dump(mode="json"), status_code=status, headers=headers)


def internal_error_response() -> JSONResponse:
    return error_response(500, ErrorCode.INTERNAL_ERROR, INTERNAL_MESSAGE)


def _error_entry(entry: Any) -> Any:
    """A JSON-safe, PII-masked copy of one validation error entry (dict or pydantic model)."""
    plain = entry.model_dump(mode="json") if isinstance(entry, BaseModel) else entry
    return mask_pii(plain)


async def _domain_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    status, code = next(_DOMAIN_STATUS[cls] for cls in type(exc).__mro__ if cls in _DOMAIN_STATUS)
    details: dict[str, Any] = {}
    if isinstance(exc, PolicyViolationError):
        details["reason_codes"] = list(exc.reason_codes)
    if isinstance(exc, ForbiddenError) and exc.required_roles:
        details["required_roles"] = list(exc.required_roles)
    if isinstance(exc, ValidationError) and exc.errors:
        details["errors"] = [_error_entry(entry) for entry in exc.errors]
    return error_response(status, code, exc.message, details)


async def _http_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    if exc.status_code >= 500:
        return error_response(exc.status_code, ErrorCode.INTERNAL_ERROR, INTERNAL_MESSAGE)
    code = _HTTP_CODES.get(exc.status_code, ErrorCode.VALIDATION_ERROR)
    message = _HTTP_MESSAGES.get(exc.status_code, _GENERIC_HTTP_MESSAGE)
    headers = {str(k): str(v) for k, v in (exc.headers or {}).items()}
    return error_response(exc.status_code, code, message, headers=headers)


def _field_of(error: Mapping[str, Any]) -> str:
    """The error's field path, with PAN/Aadhaar masked and no client-chosen key echoed blindly.

    An unknown (extra) key is echoed only when it is letters/underscores alone (e.g. "role"):
    any digit could be part of a PAN/Aadhaar the patterns miss (learned rule 1), so such a key
    is reported at its parent instead. Redacting the joined path is safe because the
    PAN/Aadhaar patterns never match across a ".".
    """
    loc = [part for part in error["loc"] if part != "body"]
    if error.get("type") == "extra_forbidden" and loc and not _SAFE_KEY.fullmatch(str(loc[-1])):
        loc = loc[:-1]
    return redact_text(".".join(str(part) for part in loc)) or "body"


async def _request_validation_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    errors = [
        {"field": _field_of(error), "message": redact_text(str(error["msg"]))}
        for error in exc.errors()
    ]
    return error_response(
        422, ErrorCode.VALIDATION_ERROR, "Request validation failed", {"errors": errors}
    )


def register_error_handlers(app: FastAPI) -> None:
    for error_class in _DOMAIN_STATUS:
        app.add_exception_handler(error_class, _domain_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _request_validation_error)
