"""VULN-001 (learned rule 1): an uploaded filename never keeps a raw PAN or Aadhaar.

The stored name is the basename with every PAN/Aadhaar redacted, so the upload response,
the application detail (EP-17) and the DOCUMENT_UPLOADED audit row show only masked values.
"""

import pytest
from fastapi.testclient import TestClient

from src.service.document_service import safe_filename
from src.types.errors import ValidationError
from tests.api.conftest import SignIn
from tests.factories.underwriting_api import OWNER, PDF, audit_rows, submit

PAN_VARIANTS = ("ABCDE1234F", "abcde1234f")
AADHAAR_VARIANTS = ("123456789012", "1234 5678 9012", "1234-5678-9012")
RAW_FRAGMENTS = ("ABCDE1234F", "abcde1234f", "123456789012", "1234 5678 9012", "1234-5678-9012")


def _upload(client: TestClient, sign_in_as: SignIn, filename: str) -> tuple[str, str]:
    app = submit()
    document = app.documents[0]
    response = client.post(
        f"/api/v1/applications/{app.id}/documents/{document.id}/upload",
        headers=sign_in_as(OWNER),
        files={"file": (filename, PDF, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    detail = client.get(f"/api/v1/applications/{app.id}", headers=sign_in_as("u-underwriter"))
    return response.text, detail.text


@pytest.mark.parametrize("pan", PAN_VARIANTS)
@pytest.mark.parametrize("aadhaar", AADHAAR_VARIANTS)
def test_pii_in_filename_is_masked_in_response_detail_and_audit(
    client: TestClient, sign_in_as: SignIn, pan: str, aadhaar: str
) -> None:
    upload_body, detail_body = _upload(client, sign_in_as, f"{pan} {aadhaar}.pdf")
    audit = str(audit_rows("DOCUMENT_UPLOADED"))
    for raw in RAW_FRAGMENTS:
        assert raw not in upload_body
        assert raw not in detail_body
        assert raw not in audit
    assert "XXXXX1234X" in upload_body
    assert "XXXX XXXX 9012" in upload_body


def test_filename_is_reduced_to_its_basename(client: TestClient, sign_in_as: SignIn) -> None:
    upload_body, _ = _upload(client, sign_in_as, "..\\..\\C:/etc/payslip.pdf")
    assert '"filename":"payslip.pdf"' in upload_body.replace(" ", "")


def _raw_multipart(filename: bytes) -> tuple[bytes, str]:
    """A multipart body carrying `filename` byte for byte (HTTP clients would escape it)."""
    boundary = "vuln001boundary"
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="'.encode()
        + filename
        + b'"\r\nContent-Type: application/pdf\r\n\r\n'
    )
    body = head + PDF + f"\r\n--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


@pytest.mark.parametrize("filename", [b"pay\x7fslip.pdf", b"pay\x01slip.pdf", b"pay\x00slip.pdf"])
def test_control_characters_in_filename_are_rejected(
    client: TestClient, sign_in_as: SignIn, filename: bytes
) -> None:
    app = submit()
    document = app.documents[0]
    body, content_type = _raw_multipart(filename)
    response = client.post(
        f"/api/v1/applications/{app.id}/documents/{document.id}/upload",
        headers={**sign_in_as(OWNER), "Content-Type": content_type},
        content=body,
    )
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("filename", ["pay\x00slip.pdf", "pay\nslip.pdf", "pay\rslip.pdf"])
def test_safe_filename_rejects_nul_and_line_breaks(filename: str) -> None:
    # HTTP clients percent-encode these in multipart headers; other clients may not.
    with pytest.raises(ValidationError):
        safe_filename(filename)


def test_safe_filename_masks_after_taking_the_basename() -> None:
    assert safe_filename("dir\\ABCDE1234F/x/1234-5678-9012.pdf") == "XXXX XXXX 9012.pdf"
