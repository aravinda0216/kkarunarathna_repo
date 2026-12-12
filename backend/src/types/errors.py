"""Domain error hierarchy. Each error carries a stable machine code (api-contracts.md)."""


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
    code = "FORBIDDEN"
    default_message = "Operation not permitted"


class ValidationError(DomainError):
    code = "VALIDATION_ERROR"
    default_message = "Validation failed"


class InvalidStateTransitionError(DomainError):
    code = "INVALID_STATE"
    default_message = "Invalid state transition"


class AppendOnlyViolationError(DomainError):
    """An ORM update or delete was attempted on an append-only row (data-models.md section 1)."""

    code = "APPEND_ONLY_VIOLATION"
    default_message = "Append-only record cannot be modified"
