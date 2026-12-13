"""Domain error hierarchy. Each error carries a stable machine code (api-contracts.md)."""

from collections.abc import Iterable
from typing import Any


class DomainError(Exception):
    """Base class for all domain errors."""

    code: str = "DOMAIN_ERROR"
    default_message: str = "Domain error"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class PolicyViolationError(DomainError):
    code = "POLICY_VIOLATION"
    default_message = "Policy violation"

    def __init__(self, reason_codes: list[str], message: str | None = None) -> None:
        super().__init__(message)
        self.reason_codes = list(reason_codes)


class NotFoundError(DomainError):
    code = "NOT_FOUND"
    default_message = "Resource not found"


class ForbiddenError(DomainError):
    """The caller's role may not perform the operation; `required_roles` feeds details."""

    code = "FORBIDDEN"
    default_message = "Operation not permitted"

    def __init__(self, message: str | None = None, required_roles: Iterable[str] = ()) -> None:
        super().__init__(message)
        self.required_roles = [str(role) for role in required_roles]


class ValidationError(DomainError):
    """Invalid input; `errors` holds {product_code, field, message}-style entries for details."""

    code = "VALIDATION_ERROR"
    default_message = "Validation failed"

    def __init__(self, message: str | None = None, errors: Iterable[Any] = ()) -> None:
        super().__init__(message)
        self.errors: list[Any] = list(errors)


class InvalidStateTransitionError(DomainError):
    code = "INVALID_STATE"
    default_message = "Invalid state transition"


class AppendOnlyViolationError(DomainError):
    """An ORM update or delete was attempted on an append-only row (data-models.md section 1)."""

    code = "APPEND_ONLY_VIOLATION"
    default_message = "Append-only record cannot be modified"
