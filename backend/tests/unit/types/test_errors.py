import pytest

from src.types.errors import (
    DomainError,
    ForbiddenError,
    InvalidStateTransitionError,
    NotFoundError,
    PolicyViolationError,
    ValidationError,
)


def test_policy_violation_carries_reason_codes() -> None:
    err = PolicyViolationError(reason_codes=["R-INC-01"])
    assert err.code == "POLICY_VIOLATION"
    assert err.reason_codes == ["R-INC-01"]
    assert isinstance(err, Exception)


def test_policy_violation_copies_reason_codes() -> None:
    codes = ["R-INC-01"]
    err = PolicyViolationError(codes, "Income too low")
    codes.append("X")
    assert err.reason_codes == ["R-INC-01"]
    assert str(err) == "Income too low"


@pytest.mark.parametrize(
    ("cls", "code"),
    [
        (NotFoundError, "NOT_FOUND"),
        (ForbiddenError, "FORBIDDEN"),
        (ValidationError, "VALIDATION_ERROR"),
        (InvalidStateTransitionError, "INVALID_STATE"),
    ],
)
def test_error_codes_and_default_construction(cls: type[DomainError], code: str) -> None:
    err = cls()
    assert err.code == code
    assert isinstance(err, DomainError)
    assert isinstance(err, Exception)
    assert err.message


def test_custom_message() -> None:
    assert NotFoundError("Loan L-1 missing").message == "Loan L-1 missing"
