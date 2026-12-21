"""VULN-006 (learned rule 1): underwriter and admin free text never keeps a raw PAN/Aadhaar.

A document rejection reason, an application rejection comment, a re-upload comment and an
override comment are stored and returned with every PAN/Aadhaar masked.
"""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import text

from src.repository import database
from tests.api.conftest import SignIn
from tests.factories.admin_api import OVERRIDE_REASON, auto_rejected
from tests.factories.underwriting_api import OWNER, document_path, pdf_file, submit

RAW = ("ABCDE1234F", "abcde1234f", "123456789012", "1234 5678 9012", "1234-5678-9012")
NOTE = "Applicant ABCDE1234F / abcde1234f gave Aadhaar 1234 5678 9012 and 1234-5678-9012"


def _stored_text() -> str:
    """Every free-text column a review action can write, as one string."""
    queries = (
        "SELECT rejection_reason FROM documents",
        "SELECT comment FROM decisions",
        "SELECT comment FROM overrides",
        "SELECT summary || ' ' || COALESCE(changes, '') FROM audit_log",
    )
    with database.SessionLocal() as session:
        return " ".join(str(row[0]) for q in queries for row in session.execute(text(q)))


def _assert_masked(*bodies: Any) -> None:
    blob = " ".join(str(b) for b in bodies) + _stored_text()
    for raw in RAW:
        assert raw not in blob
    assert "XXXXX1234X" in blob


def test_document_rejection_reason_is_masked(client: TestClient, sign_in_as: SignIn) -> None:
    app = submit()
    doc = app.documents[0]
    client.post(
        document_path(app.id, doc.id, "upload"), headers=sign_in_as(OWNER), files=pdf_file()
    )
    reject = client.post(
        document_path(app.id, doc.id, "reject"),
        headers=sign_in_as("u-underwriter"),
        json={"reason": NOTE},
    )
    assert reject.status_code == 200, reject.text
    detail = client.get(f"/api/v1/applications/{app.id}", headers=sign_in_as(OWNER))
    _assert_masked(reject.text, detail.text)


def test_reupload_and_application_reject_comments_are_masked(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    doc = app.documents[0]
    underwriter = sign_in_as("u-underwriter")
    client.post(
        document_path(app.id, doc.id, "upload"), headers=sign_in_as(OWNER), files=pdf_file()
    )
    client.post(document_path(app.id, doc.id, "reject"), headers=underwriter, json={"reason": "x"})
    reupload = client.post(
        f"/api/v1/applications/{app.id}/request-reupload",
        headers=underwriter,
        json={"comment": NOTE},
    )
    assert reupload.status_code == 200, reupload.text
    reject = client.post(
        f"/api/v1/applications/{app.id}/reject",
        headers=underwriter,
        json={"reason_code": "R-DOC-01", "comment": NOTE},
    )
    assert reject.status_code == 200, reject.text
    staff = client.get(f"/api/v1/applications/{app.id}", headers=underwriter)
    owner = client.get(f"/api/v1/applications/{app.id}", headers=sign_in_as(OWNER))
    _assert_masked(staff.text, owner.text)


def test_override_comment_is_masked(client: TestClient, sign_in_as: SignIn) -> None:
    app = auto_rejected()
    response = client.post(
        f"/api/v1/admin/applications/{app.id}/override",
        headers=sign_in_as("u-admin"),
        json={"reason_code": OVERRIDE_REASON, "comment": NOTE},
    )
    assert response.status_code == 200, response.text
    detail = client.get(f"/api/v1/applications/{app.id}", headers=sign_in_as("u-admin"))
    _assert_masked(response.text, detail.text)
