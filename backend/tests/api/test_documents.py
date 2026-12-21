"""E6-S2 AC1 / F128, F129: EP-18 document upload by the owning applicant."""

import json

import pytest
from fastapi.testclient import TestClient

from src.service.document_service import MAX_UPLOAD_BYTES
from src.types.enums import ApplicationState, DocumentStatus, Role
from tests.api.conftest import SignIn
from tests.conftest import LogCapture
from tests.factories.underwriting_api import (
    MISSING_APPLICATION,
    MISSING_DOCUMENT,
    OTHER_APPLICANT,
    OWNER,
    PDF,
    PERSONAL_MAX_TENURE,
    USER_BY_ROLE,
    application_state,
    audit_rows,
    document_path,
    pdf_file,
    set_document_status,
    set_state,
    submit,
)


def _upload_path(application_id: str, document_id: str) -> str:
    return document_path(application_id, document_id, "upload")


def test_ac1_owner_upload_returns_metadata_with_status_uploaded(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    document = app.documents[0]
    response = client.post(
        _upload_path(app.id, document.id), headers=sign_in_as(OWNER), files=pdf_file()
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == document.id
    assert body["application_id"] == app.id
    assert body["status"] == DocumentStatus.UPLOADED
    assert (body["filename"], body["size_bytes"]) == ("salary-slip.pdf", len(PDF))
    assert body["content_type"] == "application/pdf"
    assert body["uploaded_at"]
    assert body["application_state"] == app.state
    assert (body["reviewed_by"], body["rejection_reason"]) == (None, None)


@pytest.mark.parametrize(
    ("content_type", "filename", "content"),
    [
        ("application/pdf", "id-card.pdf", PDF),
        ("image/jpeg", "id-card.jpg", b"\xff\xd8\xff\xe0 jpeg"),
        ("image/png", "id-card.png", b"\x89PNG\r\n\x1a\n png"),
    ],
)
def test_ac1_every_allowed_content_type_is_accepted(
    client: TestClient, sign_in_as: SignIn, content_type: str, filename: str, content: bytes
) -> None:
    app = submit()
    response = client.post(
        _upload_path(app.id, app.documents[0].id),
        headers=sign_in_as(OWNER),
        files=pdf_file(content=content, content_type=content_type, filename=filename),
    )
    assert response.status_code == 200
    assert response.json()["content_type"] == content_type


def test_ac1_uploaded_content_never_reaches_response_audit_or_logs(
    client: TestClient, sign_in_as: SignIn, logs: LogCapture
) -> None:
    app = submit()
    response = client.post(
        _upload_path(app.id, app.documents[0].id), headers=sign_in_as(OWNER), files=pdf_file()
    )
    assert response.status_code == 200
    marker = "ZQXJ-salary-credit-line"
    assert marker not in response.text
    assert "%PDF" not in response.text
    rows = audit_rows("DOCUMENT_UPLOADED")
    assert len(rows) == 1
    assert json.loads(rows[0]["changes"]) == {
        "application_id": app.id,
        "filename": "salary-slip.pdf",
        "size_bytes": len(PDF),
    }
    assert marker not in json.dumps(rows, default=str)
    assert marker not in logs.text()
    assert "%PDF" not in logs.text()


def test_ac1_another_applicant_gets_404(client: TestClient, sign_in_as: SignIn) -> None:
    app = submit()
    document = app.documents[0]
    response = client.post(
        _upload_path(app.id, document.id), headers=sign_in_as(OTHER_APPLICANT), files=pdf_file()
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
    assert audit_rows("DOCUMENT_UPLOADED") == []


def test_ac1_unknown_application_or_document_gets_404(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    headers = sign_in_as(OWNER)
    for path in (
        _upload_path(MISSING_APPLICATION, app.documents[0].id),
        _upload_path(app.id, MISSING_DOCUMENT),
    ):
        response = client.post(path, headers=headers, files=pdf_file())
        assert response.status_code == 404, path
        assert response.json()["code"] == "NOT_FOUND", path


def test_ac1_document_of_another_application_gets_404(
    client: TestClient, sign_in_as: SignIn
) -> None:
    first, second = submit(), submit(pan="TRLPA0005K")
    response = client.post(
        _upload_path(first.id, second.documents[0].id), headers=sign_in_as(OWNER), files=pdf_file()
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "file",
    [
        pdf_file(content_type="text/plain", filename="notes.txt"),
        pdf_file(content=b""),
        pdf_file(filename=""),
    ],
    ids=["bad-content-type", "empty-file", "no-filename"],
)
def test_ac1_bad_file_is_422(
    client: TestClient, sign_in_as: SignIn, file: dict[str, tuple[str, bytes, str]]
) -> None:
    app = submit()
    response = client.post(
        _upload_path(app.id, app.documents[0].id), headers=sign_in_as(OWNER), files=file
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac1_file_over_10_mib_is_422(client: TestClient, sign_in_as: SignIn) -> None:
    app = submit()
    too_large = pdf_file(content=b"%PDF-1.4\n" + b"0" * MAX_UPLOAD_BYTES)
    response = client.post(
        _upload_path(app.id, app.documents[0].id), headers=sign_in_as(OWNER), files=too_large
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert application_state(app.id) == app.state


def test_upload_body_far_over_the_limit_is_rejected_before_parsing(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    huge = pdf_file(content=b"%PDF-1.4\n" + b"0" * (MAX_UPLOAD_BYTES + 1024 * 1024))
    response = client.post(
        _upload_path(app.id, app.documents[0].id), headers=sign_in_as(OWNER), files=huge
    )
    assert response.status_code == 413
    assert application_state(app.id) == app.state


def test_ac1_missing_file_part_is_422(client: TestClient, sign_in_as: SignIn) -> None:
    app = submit()
    response = client.post(
        _upload_path(app.id, app.documents[0].id),
        headers=sign_in_as(OWNER),
        data={"note": "forgot the file"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_ac1_upload_to_an_uploaded_document_is_409(client: TestClient, sign_in_as: SignIn) -> None:
    app = submit()
    path, headers = _upload_path(app.id, app.documents[0].id), sign_in_as(OWNER)
    assert client.post(path, headers=headers, files=pdf_file()).status_code == 200
    response = client.post(path, headers=headers, files=pdf_file())
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"


def test_ac1_upload_while_auto_rejected_is_409(client: TestClient, sign_in_as: SignIn) -> None:
    app = submit(tenure_months=PERSONAL_MAX_TENURE + 1)
    assert app.state == ApplicationState.AUTO_REJECTED
    response = client.post(
        _upload_path(app.id, app.documents[0].id), headers=sign_in_as(OWNER), files=pdf_file()
    )
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"


def test_ac1_reupload_of_last_rejected_document_surfaces_the_restored_state(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    rejected = app.documents[0]
    set_document_status(rejected.id, DocumentStatus.UPLOADED)
    set_document_status(rejected.id, DocumentStatus.REJECTED)
    uw = sign_in_as(USER_BY_ROLE[Role.UNDERWRITER])
    reupload = client.post(f"/api/v1/applications/{app.id}/request-reupload", headers=uw)
    assert reupload.json()["state"] == ApplicationState.DOCS_PENDING
    response = client.post(
        _upload_path(app.id, rejected.id), headers=sign_in_as(OWNER), files=pdf_file()
    )
    assert response.status_code == 200, response.text
    assert response.json()["application_state"] == app.state == application_state(app.id)


def test_ac1_upload_in_docs_pending_with_another_rejected_document_stays_pending(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    for document in app.documents[:2]:
        set_document_status(document.id, DocumentStatus.REJECTED)
    set_state(app.id, ApplicationState.DOCS_PENDING)
    response = client.post(
        _upload_path(app.id, app.documents[0].id), headers=sign_in_as(OWNER), files=pdf_file()
    )
    assert response.status_code == 200
    assert response.json()["application_state"] == ApplicationState.DOCS_PENDING
