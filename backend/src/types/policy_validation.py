"""Policy validation vocabulary: required reason codes, document types, messages and the error
model. The BR-19 checks themselves live in src/domain/policy_validator.py."""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict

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


class PolicyValidationError(BaseModel):
    """One validation failure; product_code is None for document-level errors."""

    model_config = ConfigDict(frozen=True)

    product_code: str | None
    field: str
    message: str
