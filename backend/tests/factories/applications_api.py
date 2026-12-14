"""EP-15..EP-17 test helpers: request bodies and calls through the real HTTP routes."""

from typing import Any

from fastapi.testclient import TestClient

APPLICATIONS = "/api/v1/applications"
APPLICANT_1 = "u-applicant-1"
APPLICANT_2 = "u-applicant-2"
RAW_PAN = "ABCDE1234F"
RAW_AADHAAR = "123456789012"
RAW_AADHAAR_SPACED = "1234 5678 9012"
R_INC_01_MESSAGE = "Your monthly income is below the minimum required for this product."


def submit_body(**overrides: Any) -> dict[str, Any]:
    """A valid PERSONAL request (seed policy v1) an applicant born 1990-03-01 would send."""
    body: dict[str, Any] = {
        "product_code": "PERSONAL",
        "amount": "500000.00",
        "tenure_months": 36,
        "declared_monthly_income": "120000.00",
        "date_of_birth": "1990-03-01",
        "pan": "TRLPA0002K",
        "aadhaar": "800000000101",
    }
    body.update(overrides)
    return body


def submit(client: TestClient, headers: dict[str, str], **overrides: Any) -> dict[str, Any]:
    """POST a valid application and return the 201 body."""
    response = client.post(APPLICATIONS, headers=headers, json=submit_body(**overrides))
    assert response.status_code == 201, response.status_code
    body: dict[str, Any] = response.json()
    return body


def total(client: TestClient, headers: dict[str, str]) -> int:
    """`total` of the caller's application list."""
    response = client.get(APPLICATIONS, headers=headers, params={"limit": 200})
    assert response.status_code == 200, response.status_code
    count: int = response.json()["total"]
    return count
