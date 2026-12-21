"""AC-08: given an approved loan, when disbursed, the released amount and stub funding source
are recorded (through EP-31, E8-S4 AC1)."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.repository import database
from src.repository.models.application import ApplicationStateHistory
from src.repository.models.loan import Disbursement, Instalment, Loan
from tests.factories.operations_api import OPERATOR_ID, business_date, create_loan

pytestmark = pytest.mark.ac("AC-08")


def _token(client: TestClient) -> str:
    response = client.post("/api/v1/auth/sign-in", json={"user_id": OPERATOR_ID})
    assert response.status_code == 200
    return str(response.json()["token"])


def _schedule(loan_id: str) -> list[tuple[object, ...]]:
    with database.SessionLocal() as session:
        rows = session.scalars(
            select(Instalment)
            .where(Instalment.loan_id == loan_id)
            .order_by(Instalment.instalment_no)
        )
        return [(row.id, row.due_date, row.principal, row.interest) for row in rows]


def test_ac08_disbursing_an_approved_loan_records_amount_source_and_operator(
    client: TestClient,
) -> None:
    loan_id = create_loan(amount=Decimal("250000.00"), months=24)
    schedule_before = _schedule(loan_id)
    response = client.post(
        f"/api/v1/loans/{loan_id}/disburse",
        headers={"Authorization": f"Bearer {_token(client)}"},
        json={"funding_source": "NEFT-STUB"},
    )
    assert response.status_code == 201, response.text
    with database.SessionLocal() as session:
        record = session.scalars(select(Disbursement).where(Disbursement.loan_id == loan_id)).one()
        loan = session.get(Loan, loan_id)
        assert loan is not None
        history = session.scalars(
            select(ApplicationStateHistory.to_state)
            .where(ApplicationStateHistory.application_id == loan.application_id)
            .order_by(ApplicationStateHistory.id)
        ).all()
    assert record.released_amount == Decimal("250000.00") == loan.approved_amount
    assert (record.funding_source, record.operator_id) == ("NEFT-STUB", OPERATOR_ID)
    assert record.business_date == business_date()
    assert record.disbursed_at is not None
    assert response.json()["disbursement"]["id"] == record.id
    assert (loan.state, loan.disbursed_on) == ("ACTIVE", business_date())
    assert list(history)[-2:] == ["DISBURSED", "ACTIVE"]
    assert _schedule(loan_id) == schedule_before
