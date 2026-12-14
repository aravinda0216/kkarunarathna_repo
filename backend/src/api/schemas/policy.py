"""Policy Manager request bodies and API-only wrappers (EP-13, EP-14, EP-36)."""

from collections.abc import Mapping
from typing import Any, Final

from pydantic import BaseModel, ConfigDict

from src.config.masking import redact_text
from src.types.money import Money, Rate
from src.types.policy_document import Product, RequiredDocument
from src.types.policy_validation import PolicyValidationError

DECIMAL_STRING_FIELDS: Final[tuple[str, ...]] = tuple(
    name
    for name, field in Product.model_fields.items()
    if field.annotation is Money or field.annotation is Rate
)
_NOT_A_STRING: Final = 'Money and rate values must be JSON strings, e.g. "25000.00"'


class PolicyValidateRequest(BaseModel):
    """`document` stays a raw object so shape errors are reported, not rejected.

    Extra top-level keys are ignored: EP-13 answers 422 only for a missing/non-object document.
    """

    document: dict[str, Any]


class PolicyPublishRequest(PolicyValidateRequest):
    model_config = ConfigDict(extra="forbid")

    change_note: str


class PolicyValidationResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    valid: bool
    errors: list[PolicyValidationError]


class PolicyEditorMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    required_reason_codes: list[str]
    document_types: list[RequiredDocument]


def wire_format_errors(document: Mapping[str, Any]) -> list[PolicyValidationError]:
    """Money/rate fields sent as JSON numbers (api-contracts 1.2); `Money` alone accepts ints."""
    products = document.get("products")
    errors: list[PolicyValidationError] = []
    for product in products if isinstance(products, list) else []:
        if not isinstance(product, Mapping):
            continue
        code = product.get("code") if isinstance(product.get("code"), str) else None
        errors.extend(
            PolicyValidationError(product_code=code, field=field, message=_NOT_A_STRING)
            for field in DECIMAL_STRING_FIELDS
            if field in product and not isinstance(product[field], str)
        )
    return errors


def redacted(errors: list[PolicyValidationError]) -> list[PolicyValidationError]:
    """Mask PAN/Aadhaar in client-derived error text (learned rule 1); a 200 body is not
    covered by the error handlers' redaction."""
    return [
        PolicyValidationError(
            product_code=redact_text(e.product_code) if e.product_code is not None else None,
            field=redact_text(e.field),
            message=redact_text(e.message),
        )
        for e in errors
    ]
