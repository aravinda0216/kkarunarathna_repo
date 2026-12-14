"""E6-S2 AC4, AC5 / F132, F133: EP-22 request-reupload and EP-23 reject an application."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.types.enums import ApplicationState, DocumentStatus, Role
from src.types.views.application_views import ApplicationDetail
from tests.api.conftest import SignIn
from tests.factories.underwriting_api import (
    MISSING_APPLICATION,
    USER_BY_ROLE,
    application_state,
    audit_rows,
    set_document_status,
    set_state,
    submit,
    table_counts,
)

UNDERWRITER = USER_BY_ROLE[Role.UNDERWRITER]
REFUSED_ROLES = [Role.APPLICANT, Role.OPERATIONS, Role.POLICY_MANAGER, Role.ADMIN]
REJECTION = {"reason_code": "R-DOC-01", "comment": "Two documents failed verification"}


def _reupload_path(app_id: str) -> str:
    return f"/api/v1/applications/{app_id}/request-reupload"


def _reject_path(app_id: str) -> str:
    return f"/api/v1/applications/{app_id}/reject"


@pytest.fixture
def with_rejected_document(client: TestClient) -> ApplicationDetail:
    app = submit()
    set_document_status(app.documents[0].id, DocumentStatus.REJECTED)
    return app


@pytest.mark.parametrize("body", [None, {}, {"comment": "  Please re-scan the payslip  "}])
def test_ac4_request_reupload_returns_docs_pending(
    client: TestClient, sign_in_as: SignIn, with_rejected_document: ApplicationDetail, body: Any
) -> None:
    app = with_rejected_document
    response = client.post(_reupload_path(app.id), headers=sign_in_as(UNDERWRITER), json=body)
    assert response.status_code == 200, response.text
    assert response.json() == {"id": app.id, "state": "DOCS_PENDING", "loan_id": None}
    assert application_state(app.id) == ApplicationState.DOCS_PENDING
    rows = audit_rows("REUPLOAD_REQUESTED")
    assert [(r["entity_id"], r["actor_id"]) for r in rows] == [(app.id, UNDERWRITER)]
    if body and body.get("comment"):
        assert rows[0]["summary"] == "Re-upload requested: Please re-scan the payslip"


def test_ac4_request_reupload_twice_is_409(
    client: TestClient, sign_in_as: SignIn, with_rejected_document: ApplicationDetail
) -> None:
    headers = sign_in_as(UNDERWRITER)
    path = _reupload_path(with_rejected_document.id)
    assert client.post(path, headers=headers).status_code == 200
    response = client.post(path, headers=headers)
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"


def test_ac4_request_reupload_without_a_rejected_document_is_409(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    response = client.post(_reupload_path(app.id), headers=sign_in_as(UNDERWRITER))
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"
    assert application_state(app.id) == app.state


@pytest.mark.parametrize(
    "body",
    [{"comment": "x" * 501}, {"comment": 7}, {"note": "extra"}],
    ids=["long", "num", "extra"],
)
def test_ac4_request_reupload_with_a_bad_comment_is_422(
    client: TestClient, sign_in_as: SignIn, with_rejected_document: ApplicationDetail, body: Any
) -> None:
    app = with_rejected_document
    response = client.post(_reupload_path(app.id), headers=sign_in_as(UNDERWRITER), json=body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert application_state(app.id) == app.state


def test_ac4_reject_application_returns_rejected_and_records_the_decision(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app = submit()
    headers = sign_in_as(UNDERWRITER)
    response = client.post(_reject_path(app.id), headers=headers, json=REJECTION)
    assert response.status_code == 200, response.text
    assert response.json() == {"id": app.id, "state": "REJECTED", "loan_id": None}
    rows = audit_rows("APPLICATION_REJECTED")
    assert [(r["entity_id"], r["actor_id"]) for r in rows] == [(app.id, UNDERWRITER)]
    second = client.post(_reject_path(app.id), headers=headers, json=REJECTION)
    assert second.status_code == 409
    assert second.json()["code"] == "INVALID_STATE"


@pytest.mark.parametrize(
    "body",
    [
        {"reason_code": "NOPE-01", "comment": "Two documents failed verification"},
        {"reason_code": "R-DOC-01", "comment": "   "},
        {"reason_code": "R-DOC-01", "comment": "x" * 1001},
        {"comment": "Two documents failed verification"},
        {"reason_code": "R-DOC-01"},
        {"reason_code": "", "comment": "Two documents failed verification"},
        {**REJECTION, "state": "APPROVED"},
    ],
    ids=["unknown-code", "blank", "long", "no-code", "no-comment", "empty-code", "extra"],
)
def test_ac4_reject_application_with_a_bad_body_is_422(
    client: TestClient, sign_in_as: SignIn, body: dict[str, str]
) -> None:
    app = submit()
    headers = sign_in_as(UNDERWRITER)
    before = table_counts()
    response = client.post(_reject_path(app.id), headers=headers, json=body)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert table_counts() == before
    assert application_state(app.id) == app.state


@pytest.mark.parametrize(
    "state", [ApplicationState.AUTO_REJECTED, ApplicationState.ACTIVE, ApplicationState.APPROVED]
)
def test_ac4_actions_in_an_invalid_state_are_409(
    client: TestClient, sign_in_as: SignIn, state: ApplicationState
) -> None:
    app = submit()
    set_document_status(app.documents[0].id, DocumentStatus.REJECTED)
    set_state(app.id, state)
    headers = sign_in_as(UNDERWRITER)
    for response in (
        client.post(_reject_path(app.id), headers=headers, json=REJECTION),
        client.post(_reupload_path(app.id), headers=headers),
    ):
        assert response.status_code == 409
        assert response.json()["code"] == "INVALID_STATE"
    assert application_state(app.id) == state


def test_ac4_actions_on_an_unknown_application_are_404(
    client: TestClient, sign_in_as: SignIn
) -> None:
    headers = sign_in_as(UNDERWRITER)
    for response in (
        client.post(_reject_path(MISSING_APPLICATION), headers=headers, json=REJECTION),
        client.post(_reupload_path(MISSING_APPLICATION), headers=headers),
    ):
        assert response.status_code == 404
        assert response.json()["code"] == "NOT_FOUND"


@pytest.mark.parametrize("role", REFUSED_ROLES)
def test_ac5_application_actions_are_403_for_non_underwriters(
    client: TestClient, sign_in_as: SignIn, with_rejected_document: ApplicationDetail, role: Role
) -> None:
    app = with_rejected_document
    headers = sign_in_as(USER_BY_ROLE[role])
    before = table_counts()
    for response in (
        client.post(_reject_path(app.id), headers=headers, json=REJECTION),
        client.post(_reupload_path(app.id), headers=headers),
    ):
        assert response.status_code == 403
        assert response.json()["code"] == "FORBIDDEN"
        assert response.json()["details"]["required_roles"] == ["UNDERWRITER"]
    assert table_counts() == before
    assert application_state(app.id) == app.state
