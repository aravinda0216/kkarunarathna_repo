"""E7-S4 AC1 / F157, F158: EP-24 POST /applications/{id}/approve (UNDERWRITER only)."""

import pytest
from fastapi.testclient import TestClient

from src.types.enums import ApplicationState, Role
from tests.api.conftest import SignIn
from tests.factories.operations_api import audit_rows, row_counts
from tests.factories.underwriting_api import (
    MISSING_APPLICATION,
    USER_BY_ROLE,
    application_state,
    set_state,
    submit,
)

UNDERWRITER = USER_BY_ROLE[Role.UNDERWRITER]
REFUSED_ROLES = [Role.APPLICANT, Role.OPERATIONS, Role.POLICY_MANAGER, Role.ADMIN]


def _approve_path(application_id: str) -> str:
    return f"/api/v1/applications/{application_id}/approve"


def _verified() -> str:
    application = submit()
    set_state(application.id, ApplicationState.DOCS_VERIFIED)
    return application.id


def test_f157_approve_returns_state_and_loan_id_and_commits(
    client: TestClient, sign_in_as: SignIn
) -> None:
    app_id = _verified()
    headers = sign_in_as(UNDERWRITER)
    before = row_counts()
    response = client.post(_approve_path(app_id), headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"id", "state", "loan_id"}
    assert (body["id"], body["state"]) == (app_id, "APPROVED")
    assert application_state(app_id) == "APPROVED"  # committed, visible to a new session
    assert row_counts()["loans"] == before["loans"] + 1
    assert [r["entity_id"] for r in audit_rows("LOAN_APPROVED")] == [body["loan_id"]]


@pytest.mark.parametrize(
    "state",
    [s for s in ApplicationState if s is not ApplicationState.DOCS_VERIFIED],
)
def test_f158_non_docs_verified_is_409_and_writes_nothing(
    client: TestClient, sign_in_as: SignIn, state: ApplicationState
) -> None:
    application = submit()
    set_state(application.id, state)
    headers = sign_in_as(UNDERWRITER)
    before = row_counts()
    response = client.post(_approve_path(application.id), headers=headers)
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE"
    assert row_counts() == before
    assert application_state(application.id) == state.value


def test_approving_twice_is_409(client: TestClient, sign_in_as: SignIn) -> None:
    app_id = _verified()
    headers = sign_in_as(UNDERWRITER)
    assert client.post(_approve_path(app_id), headers=headers).status_code == 200
    again = client.post(_approve_path(app_id), headers=headers)
    assert again.status_code == 409
    assert again.json()["code"] == "INVALID_STATE"


def test_unknown_application_is_404(client: TestClient, sign_in_as: SignIn) -> None:
    response = client.post(_approve_path(MISSING_APPLICATION), headers=sign_in_as(UNDERWRITER))
    assert response.status_code == 404


@pytest.mark.parametrize("role", REFUSED_ROLES)
def test_f157_other_roles_are_403_and_nothing_is_written(
    client: TestClient, sign_in_as: SignIn, role: Role
) -> None:
    app_id = _verified()
    headers = sign_in_as(USER_BY_ROLE[role])
    before = row_counts()
    response = client.post(_approve_path(app_id), headers=headers)
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert row_counts() == before
    assert application_state(app_id) == "DOCS_VERIFIED"


def test_approve_requires_a_token(client: TestClient) -> None:
    assert client.post(_approve_path(_verified())).status_code == 401
