"""EP-15 request validation (E5-S5 AC3): every invalid payload is 422 VALIDATION_ERROR."""

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.schemas.applications import policy_violation_details
from src.types.policy_document import PolicyDocument
from tests.api.conftest import SignIn
from tests.factories.applications_api import (
    APPLICANT_1,
    APPLICATIONS,
    R_INC_01_MESSAGE,
    submit,
    submit_body,
    total,
)
from tests.factories.policy import seed_policy_dict

_WITHOUT_PAN = {k: v for k, v in submit_body().items() if k != "pan"}
INVALID: list[tuple[str, dict[str, Any], str]] = [
    ("unknown product_code", submit_body(product_code="NOPE"), "product_code"),
    ("empty product_code", submit_body(product_code=""), "product_code"),
    ("non-numeric amount", submit_body(amount="abc"), "amount"),
    ("amount as a JSON integer", submit_body(amount=500000), "amount"),
    ("amount as a JSON float", submit_body(amount=500000.0), "amount"),
    ("amount with 3 decimals", submit_body(amount="500000.123"), "amount"),
    ("negative amount", submit_body(amount="-5.00"), "amount"),
    ("zero amount", submit_body(amount="0.00"), "amount"),
    (
        "income as a JSON number",
        submit_body(declared_monthly_income=120000),
        "declared_monthly_income",
    ),
    ("zero income", submit_body(declared_monthly_income="0"), "declared_monthly_income"),
    ("tenure of 0 months", submit_body(tenure_months=0), "tenure_months"),
    ("tenure above 600 months", submit_body(tenure_months=601), "tenure_months"),
    ("malformed date of birth", submit_body(date_of_birth="not-a-date"), "date_of_birth"),
    ("future date of birth", submit_body(date_of_birth="2999-01-01"), "date_of_birth"),
    ("malformed PAN 123", submit_body(pan="123"), "pan"),
    ("malformed PAN BAD123", submit_body(pan="BAD123"), "pan"),
    ("PAN as a JSON number", submit_body(pan=1234567890), "pan"),
    ("short Aadhaar", submit_body(aadhaar="12345"), "aadhaar"),
    ("Aadhaar with letters", submit_body(aadhaar="12345678901A"), "aadhaar"),
    ("Aadhaar with 13 digits", submit_body(aadhaar="1234567890123"), "aadhaar"),
    ("missing pan", _WITHOUT_PAN, "pan"),
    ("unexpected field", submit_body(role="ADMIN"), "role"),
]


@pytest.mark.parametrize(("label", "body", "field"), INVALID, ids=[case[0] for case in INVALID])
def test_ac3_invalid_payload_is_validation_error_and_persists_nothing(
    client: TestClient, sign_in_as: SignIn, label: str, body: dict[str, Any], field: str
) -> None:
    applicant, staff = sign_in_as(APPLICANT_1), sign_in_as("u-underwriter")
    before = total(client, staff)
    response = client.post(APPLICATIONS, headers=applicant, json=body)
    assert response.status_code == 422, label
    payload = response.json()
    assert payload["code"] == "VALIDATION_ERROR"
    assert any(error["field"] == field for error in payload["details"]["errors"]), payload
    assert total(client, staff) == before


@pytest.mark.parametrize("raw", ["BAD123", "ABCDE12345", "12345", "12345678901A"])
def test_ac3_validation_errors_never_echo_the_identifier(
    client: TestClient, sign_in_as: SignIn, raw: str
) -> None:
    response = client.post(
        APPLICATIONS, headers=sign_in_as(APPLICANT_1), json=submit_body(pan=raw, aadhaar=raw)
    )
    assert response.status_code == 422
    assert raw not in response.text


@pytest.mark.parametrize("amount", ["60000", "88884.8", "88884.88", "000100000"])
def test_ac3_decimal_strings_with_up_to_two_places_are_accepted(
    client: TestClient, sign_in_as: SignIn, amount: str
) -> None:
    body = submit(client, sign_in_as(APPLICANT_1), amount=amount, declared_monthly_income=amount)
    assert body["declared_monthly_income"] == str(Decimal(amount).quantize(Decimal("0.01")))


def test_ac2_violation_details_skip_codes_the_policy_does_not_describe() -> None:
    document = PolicyDocument.model_validate(seed_policy_dict())
    details = policy_violation_details(document, ["R-INC-01", "R-UNKNOWN-99"])
    assert details["reason_codes"] == ["R-INC-01", "R-UNKNOWN-99"]
    assert details["customer_messages"] == [R_INC_01_MESSAGE]
