"""VULN-003: an upload is accepted only when extension, declared type and magic bytes agree."""

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.factories.underwriting_api import OWNER, document_path, submit

PDF = b"%PDF-1.7\n" + b"0" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64

ACCEPTED = [
    ("a.pdf", PDF, "application/pdf"),
    ("A.PDF", PDF, "application/pdf"),
    ("a.jpg", JPEG, "image/jpeg"),
    ("a.jpeg", JPEG, "image/jpeg"),
    ("a.png", PNG, "image/png"),
]
REJECTED = [
    ("a.exe", PDF, "application/pdf"),  # extension not allowed
    ("a", PDF, "application/pdf"),  # no extension
    ("a.png", PDF, "application/pdf"),  # extension does not match the type
    ("a.pdf", b"MZ\x90\x00evil-binary", "application/pdf"),  # bytes are not a PDF
    ("a.jpg", PNG, "image/jpeg"),  # PNG bytes declared as JPEG
    ("a.png", JPEG, "image/png"),  # JPEG bytes declared as PNG
]


def _upload(client: TestClient, sign_in_as: SignIn, name: str, data: bytes, ctype: str) -> int:
    app = submit()
    response = client.post(
        document_path(app.id, app.documents[0].id, "upload"),
        headers=sign_in_as(OWNER),
        files={"file": (name, data, ctype)},
    )
    if response.status_code == 422:
        assert response.json()["code"] == "VALIDATION_ERROR"
    status: int = response.status_code
    return status


@pytest.mark.parametrize(("name", "data", "ctype"), ACCEPTED)
def test_matching_extension_type_and_signature_is_accepted(
    client: TestClient, sign_in_as: SignIn, name: str, data: bytes, ctype: str
) -> None:
    assert _upload(client, sign_in_as, name, data, ctype) == 200


@pytest.mark.parametrize(("name", "data", "ctype"), REJECTED)
def test_mismatched_or_spoofed_upload_is_rejected(
    client: TestClient, sign_in_as: SignIn, name: str, data: bytes, ctype: str
) -> None:
    assert _upload(client, sign_in_as, name, data, ctype) == 422
