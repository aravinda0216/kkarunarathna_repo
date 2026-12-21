"""EP-15 request body and the POLICY_VIOLATION details (responses reuse application_views).

Wire rules (api-contracts 1.2, EP-15): money is a decimal string (a JSON number is a 422), PAN
is upper-cased and Aadhaar has its spaces stripped before the format check. PAN and Aadhaar are
`SecretStr` from the moment they are parsed and the model hides input in errors, so neither a
repr, a log line nor a 422 body can carry the raw value (learned rule 1).
"""

import re
from collections.abc import Iterable
from decimal import Decimal
from typing import Annotated, Any, Final

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PastDate,
    SecretStr,
    WithJsonSchema,
)

from src.types.money import Money
from src.types.policy_document import PolicyDocument
from src.types.views.application_views import SubmitApplicationCommand

MONEY_INPUT_PATTERN: Final = r"^\d{1,12}(\.\d{1,2})?$"
_PAN: Final = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]")
_AADHAAR: Final = re.compile(r"[0-9]{12}")


def _positive(value: str) -> str:
    if Decimal(value) <= 0:
        raise ValueError("Must be greater than 0")
    return value


def _upper_cased(value: Any) -> Any:
    return value.strip().upper() if isinstance(value, str) else value


def _without_spaces(value: Any) -> Any:
    return value.replace(" ", "") if isinstance(value, str) else value


def _matching(pattern: re.Pattern[str], message: str) -> AfterValidator:
    def check(value: SecretStr) -> SecretStr:
        if not pattern.fullmatch(value.get_secret_value()):
            raise ValueError(message)
        return value

    return AfterValidator(check)


MoneyInput = Annotated[
    str, Field(strict=True, pattern=MONEY_INPUT_PATTERN), AfterValidator(_positive)
]
PanInput = Annotated[
    SecretStr,
    BeforeValidator(_upper_cased),
    _matching(_PAN, "PAN must be 5 letters, 4 digits and 1 letter"),
    WithJsonSchema({"type": "string", "pattern": "^[A-Za-z]{5}[0-9]{4}[A-Za-z]$"}),
]
AadhaarInput = Annotated[
    SecretStr,
    BeforeValidator(_without_spaces),
    _matching(_AADHAAR, "Aadhaar must be 12 digits"),
    WithJsonSchema({"type": "string", "pattern": "^[0-9 ]{12,14}$"}),
]


class SubmitApplicationRequest(BaseModel):
    """EP-15 body. `product_code` existence is checked by ApplicationService (active policy)."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    product_code: str = Field(min_length=1)
    amount: MoneyInput
    tenure_months: int = Field(strict=True, ge=1, le=600)
    declared_monthly_income: MoneyInput
    date_of_birth: PastDate
    pan: PanInput
    aadhaar: AadhaarInput

    def to_command(self) -> SubmitApplicationCommand:
        return SubmitApplicationCommand(
            product_code=self.product_code,
            amount=Money(self.amount),
            tenure_months=self.tenure_months,
            declared_monthly_income=Money(self.declared_monthly_income),
            date_of_birth=self.date_of_birth,
            pan=self.pan,
            aadhaar=self.aadhaar,
        )


def policy_violation_details(
    document: PolicyDocument, reason_codes: Iterable[str]
) -> dict[str, list[str]]:
    """`{reason_codes, customer_messages}` for a 422 POLICY_VIOLATION (api-contracts 1.4)."""
    codes = list(reason_codes)
    messages = {reason.code: reason.customer_message for reason in document.reason_codes}
    return {
        "reason_codes": codes,
        "customer_messages": [messages[code] for code in codes if code in messages],
    }
