"""BR-19 cross-field validation for policy documents; collects every error (not fail-fast)."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic_core import ErrorDetails

from src.types.policy_document import PolicyDocument

REQUIRED_REASON_CODES: Final[tuple[str, ...]] = (
    "A-OK-01",
    "R-AGE-01",
    "R-AMT-01",
    "R-TEN-01",
    "R-INC-01",
    "R-SCR-01",
    "R-SCR-02",
)

# Document types the editor offers (code, label); seeded with every type in policy-v1.json.
KNOWN_DOCUMENT_TYPES: Final[tuple[tuple[str, str], ...]] = (
    ("ADDRESS_PROOF", "Address proof"),
    ("ADMISSION_LETTER", "Admission letter"),
    ("BANK_STATEMENT_6M", "Bank statement (last 6 months)"),
    ("CO_APPLICANT_INCOME_PROOF", "Co-applicant income proof"),
    ("FEE_STRUCTURE", "Fee structure"),
    ("ID_PROOF", "ID proof"),
    ("INCOME_PROOF", "Income proof"),
    ("SALARY_SLIPS_3M", "Salary slips (last 3 months)"),
    ("VEHICLE_QUOTATION", "Vehicle quotation"),
)

MSG_AGE: Final = "Minimum age must be less than maximum age"
MSG_AMOUNT: Final = "Minimum amount must be less than maximum amount"
MSG_TENURE: Final = "Minimum tenure must be less than maximum tenure"
MSG_CUTOFFS: Final = "Auto-reject score must be less than auto-approve score"
MSG_SCORE_RANGE: Final = "Score must be between 300 and 900"
MSG_RATE: Final = "Rate must be greater than 0"
MSG_DOCS: Final = "At least one required document is needed"
MSG_DUPLICATE_PRODUCT: Final = "Product code must be unique"

_SCORE_MIN: Final = 300
_SCORE_MAX: Final = 900
_SCORE_FIELDS: Final = ("auto_reject_score", "auto_approve_score")
_EXTRA_FORBIDDEN: Final = "extra_forbidden"
_DOCUMENT_FIELD: Final = "document"
_PRODUCT_FIELD: Final = "product"


class PolicyValidationError(BaseModel):
    """One validation failure; product_code is None for document-level errors."""

    model_config = ConfigDict(frozen=True)

    product_code: str | None
    field: str
    message: str


def _as_int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _as_decimal(value: Any) -> Decimal | None:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str | int) and not isinstance(value, bool):
        try:
            return Decimal(value)
        except InvalidOperation:
            return None
    return None


def _check_product(product: Mapping[str, Any], code: str | None) -> list[PolicyValidationError]:
    errors: list[PolicyValidationError] = []

    def add(field: str, message: str) -> None:
        errors.append(PolicyValidationError(product_code=code, field=field, message=message))

    min_age, max_age = _as_int(product.get("min_age")), _as_int(product.get("max_age"))
    if min_age is not None and max_age is not None and min_age >= max_age:
        add("min_age", MSG_AGE)

    min_amt, max_amt = (
        _as_decimal(product.get("min_amount")),
        _as_decimal(product.get("max_amount")),
    )
    if min_amt is not None and max_amt is not None and min_amt >= max_amt:
        add("min_amount", MSG_AMOUNT)

    min_ten = _as_int(product.get("min_tenure_months"))
    max_ten = _as_int(product.get("max_tenure_months"))
    if min_ten is not None and max_ten is not None and min_ten >= max_ten:
        add("min_tenure_months", MSG_TENURE)

    for field in _SCORE_FIELDS:
        score = _as_int(product.get(field))
        if score is not None and not _SCORE_MIN <= score <= _SCORE_MAX:
            add(field, MSG_SCORE_RANGE)
    reject, approve = (
        _as_int(product.get("auto_reject_score")),
        _as_int(product.get("auto_approve_score")),
    )
    if reject is not None and approve is not None and reject >= approve:
        add("auto_reject_score", MSG_CUTOFFS)

    rate = _as_decimal(product.get("annual_rate"))
    if rate is not None and rate <= 0:
        add("annual_rate", MSG_RATE)

    documents = product.get("required_documents")
    if isinstance(documents, list) and not documents:
        add("required_documents", MSG_DOCS)
    return errors


def _check_reason_codes(reason_codes: Any) -> list[PolicyValidationError]:
    if not isinstance(reason_codes, list):
        return []
    errors: list[PolicyValidationError] = []
    seen: set[str] = set()
    for entry in reason_codes:
        code = entry.get("code") if isinstance(entry, Mapping) else None
        if not isinstance(code, str):
            continue
        if code in seen:
            errors.append(
                PolicyValidationError(
                    product_code=None, field="reason_codes", message=f"Code already exists: {code}"
                )
            )
        seen.add(code)
    errors.extend(
        PolicyValidationError(
            product_code=None,
            field="reason_codes",
            message=f"Required reason code missing: {required}",
        )
        for required in REQUIRED_REASON_CODES
        if required not in seen
    )
    return errors


def _shape_error(item: ErrorDetails, product_codes: list[str | None]) -> PolicyValidationError:
    """One pydantic error as a PolicyValidationError.

    An unknown (extra) key is client-chosen text that may itself be a PAN/Aadhaar
    (learned rule 1), so it is reported at its parent location and never echoed here.
    The API layer still masks every returned field (the types layer alone is not PII-safe).
    """
    loc = tuple(item["loc"])
    if item["type"] == _EXTRA_FORBIDDEN:
        loc = loc[:-1]
    if len(loc) >= 2 and loc[0] == "products" and isinstance(loc[1], int):
        code = product_codes[loc[1]] if loc[1] < len(product_codes) else None
        if len(loc) >= 3:
            return PolicyValidationError(product_code=code, field=str(loc[2]), message=item["msg"])
        if code is not None:
            return PolicyValidationError(
                product_code=code, field=_PRODUCT_FIELD, message=item["msg"]
            )
    if not loc:
        return PolicyValidationError(
            product_code=None, field=_DOCUMENT_FIELD, message=f"{_DOCUMENT_FIELD}: {item['msg']}"
        )
    where = ".".join(str(part) for part in loc)
    return PolicyValidationError(
        product_code=None, field=str(loc[0]), message=f"{where}: {item['msg']}"
    )


def _shape_errors(
    document: dict[str, Any], product_codes: list[str | None]
) -> list[PolicyValidationError]:
    try:
        PolicyDocument.model_validate(document)
    except ValidationError as exc:
        return [_shape_error(item, product_codes) for item in exc.errors()]
    return []


def validate_policy(document: Mapping[str, Any] | PolicyDocument) -> list[PolicyValidationError]:
    """Return every BR-19 / structural error in the policy (empty list means valid)."""
    if isinstance(document, PolicyDocument):
        raw: Any = document.model_dump(mode="json")
    else:
        raw = dict(document) if isinstance(document, Mapping) else document
    if not isinstance(raw, dict):
        return [
            PolicyValidationError(
                product_code=None, field="document", message="Policy document must be an object"
            )
        ]

    errors: list[PolicyValidationError] = []
    products = raw.get("products")
    product_codes: list[str | None] = []
    seen_codes: set[str] = set()
    for entry in products if isinstance(products, list) else []:
        if not isinstance(entry, Mapping):
            product_codes.append(None)
            continue
        code = entry.get("code") if isinstance(entry.get("code"), str) else None
        product_codes.append(code)
        errors.extend(_check_product(entry, code))
        if code is not None:
            if code in seen_codes:
                errors.append(
                    PolicyValidationError(
                        product_code=code, field="code", message=MSG_DUPLICATE_PRODUCT
                    )
                )
            seen_codes.add(code)
    errors.extend(_check_reason_codes(raw.get("reason_codes")))

    covered = {(e.product_code, e.field) for e in errors}
    errors.extend(
        e for e in _shape_errors(raw, product_codes) if (e.product_code, e.field) not in covered
    )
    return list(dict.fromkeys(errors))
