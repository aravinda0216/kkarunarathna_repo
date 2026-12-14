"""E6-S2 AC3, AC5 / F131, F133: EP-19 verify and EP-20 reject a document (UNDERWRITER only)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.types.enums import ApplicationState, DocumentStatus, Role
from src.types.views.application_views import ApplicationDetail
from tests.api.conftest import SignIn
from tests.factories.underwriting_api import (
    MISSING_DOCUMENT,
    USER_BY_ROLE,
    application_state,
    audit_rows,
    document_path,
    set_document_status,
    submit,
    table_counts,
)

UNDERWRITER = USER_BY_ROLE[Role.UNDERWRITER]
REFUSED_ROLES = [Role.APPLICANT, Role.OPERATIONS, Role.POLICY_MANAGER, Role.ADMIN]


@pytest.fixture
def uploaded(client: TestClient) -> ApplicationDetail:
    """A submitted application whose every document is UPLOADED."""
    app = submit()
    for document in app.documents:
        set_document_status(document.id, DocumentStatus.UPLOADED)
    return app


def _post(
    client: TestClient, headers: dict[str, str], app_id: str, doc_id: str, action: str, **kw: Any
) -> Any:
    return client.post(document_path(app_id, doc_id, action), headers=headers, **kw)


def test_ac3_verify_returns_the_verified_document(
    client: TestClient, sign_in_as: SignIn, uploaded: ApplicationDetail
) -> None:
    document = uploaded.documents[0]
    response = _post(client, sign_in_as(UNDERWRITER), uploaded.id, document.id, "verify")
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["id"], body["status"]) == (document.id, DocumentStatus.VERIFIED)
    assert body["reviewed_by"] == UNDERWRITER
    assert body["reviewed_at"]
    assert body["application_state"] == uploaded.state
    assert [row["entity_id"] for row in audit_rows("DOCUMENT_VERIFIED")] == [document.id]


def test_ac3_verifying_the_last_document_moves_the_application_to_docs_verified(
    client: TestClient, sign_in_as: SignIn, uploaded: ApplicationDetail
) -> None:
    headers = sign_in_as(UNDERWRITER)
    states = [
        _post(client, headers, uploaded.id, d.id, "verify").json()["application_state"]
        for d in uploaded.documents
    ]
    assert states[:-1] == [uploaded.state] * (len(states) - 1)
    assert states[-1] == ApplicationState.DOCS_VERIFIED == application_state(uploaded.id)


def test_ac3_reject_returns_the_rejected_document_with_trimmed_reason(
    client: TestClient, sign_in_as: SignIn, uploaded: ApplicationDetail
) -> None:
    document = uploaded.documents[1]
    response = _post(
        client,
        sign_in_as(UNDERWRITER),
        uploaded.id,
        document.id,
        "reject",
        json={"reason": "  Address proof is blurred  "},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["status"], body["rejection_reason"]) == (
        DocumentStatus.REJECTED,
        "Address proof is blurred",
    )
    assert body["reviewed_by"] == UNDERWRITER
    assert body["application_state"] == uploaded.state


def test_ac3_reject_accepts_a_500_character_reason(
    client: TestClient, sign_in_as: SignIn, uploaded: ApplicationDetail
) -> None:
    reason = "Unreadable " * 45 + "x" * 5
    assert len(reason) == 500
    response = _post(
        client,
        sign_in_as(UNDERWRITER),
        uploaded.id,
        uploaded.documents[0].id,
        "reject",
        json={"reason": reason},
    )
    assert response.status_code == 200
    assert response.json()["rejection_reason"] == reason


@pytest.mark.parametrize(
    "body",
    [None, {}, {"reason": ""}, {"reason": "   "}, {"reason": "x" * 501}, {"reason": 42}],
    ids=["no-body", "empty", "blank", "whitespace", "too-long", "number"],
)
def test_ac3_reject_without_a_valid_reason_is_422(
    client: TestClient, sign_in_as: SignIn, uploaded: ApplicationDetail, body: Any
) -> None:
    headers = sign_in_as(UNDERWRITER)
    before = table_counts()
    response = _post(client, headers, uploaded.id, uploaded.documents[0].id, "reject", json=body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert table_counts() == before


def test_ac3_reject_with_an_unexpected_field_is_422(
    client: TestClient, sign_in_as: SignIn, uploaded: ApplicationDetail
) -> None:
    response = _post(
        client,
        sign_in_as(UNDERWRITER),
        uploaded.id,
        uploaded.documents[0].id,
        "reject",
        json={"reason": "Blurred", "status": "VERIFIED"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("status", [DocumentStatus.PENDING, DocumentStatus.VERIFIED])
@pytest.mark.parametrize("action", ["verify", "reject"])
def test_ac3_review_of_a_document_that_is_not_uploaded_is_409(
    client: TestClient, sign_in_as: SignIn, status: DocumentStatus, action: str
) -> None:
    app = submit()
    document = app.documents[0]
    if status is DocumentStatus.VERIFIED:
        set_document_status(document.id, status)
    response = _post(
        client, sign_in_as(UNDERWRITER), app.id, document.id, action, json={"reason": "Expired"}
    )
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"


@pytest.mark.parametrize("action", ["verify", "reject"])
def test_ac3_unknown_document_or_one_of_another_application_is_404(
    client: TestClient, sign_in_as: SignIn, uploaded: ApplicationDetail, action: str
) -> None:
    other = submit(pan="TRLPA0005K")
    set_document_status(other.documents[0].id, DocumentStatus.UPLOADED)
    headers = sign_in_as(UNDERWRITER)
    for doc_id in (MISSING_DOCUMENT, other.documents[0].id):
        response = _post(client, headers, uploaded.id, doc_id, action, json={"reason": "Expired"})
        assert response.status_code == 404, doc_id
        assert response.json()["code"] == "NOT_FOUND", doc_id
    assert audit_rows("DOCUMENT_VERIFIED") == audit_rows("DOCUMENT_REJECTED") == []


@pytest.mark.parametrize("role", REFUSED_ROLES)
@pytest.mark.parametrize("action", ["verify", "reject"])
def test_ac5_verification_endpoints_are_403_for_non_underwriters(
    client: TestClient,
    sign_in_as: SignIn,
    uploaded: ApplicationDetail,
    role: Role,
    action: str,
) -> None:
    headers = sign_in_as(USER_BY_ROLE[role])
    before = table_counts()
    response = _post(
        client, headers, uploaded.id, uploaded.documents[0].id, action, json={"reason": "Expired"}
    )
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert response.json()["details"]["required_roles"] == ["UNDERWRITER"]
    assert table_counts() == before
