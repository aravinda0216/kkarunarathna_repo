"""E8-S2 AC1-AC4 / F171-F174: one full release that activates the loan."""

import json
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.disbursement_repository import DisbursementRepository
from src.repository.models.application import Application
from src.repository.models.loan import Loan
from src.repository.schedule_repository import ScheduleRepository
from src.service.clock_service import ClockService
from src.service.disbursement_service import DisbursementService
from src.types.enums import FundingSource, Role
from src.types.errors import InvalidStateTransitionError, NotFoundError, ValidationError
from src.types.identity import Actor
from src.types.money import Money
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_scheduled_loan

OPS = Actor(user_id="u-operations", role=Role.OPERATIONS, display_name="Meera Iyer")
TODAY = date(2027, 1, 10)


@pytest.fixture
def service(session: Session) -> DisbursementService:
    seed_prerequisites(session)
    ClockService(session).initialise(TODAY)
    return DisbursementService(session)


def approved(session: Session, **options: object) -> tuple[Loan, Application]:
    loan, _ = make_scheduled_loan(session, state="APPROVED", approved_on=TODAY, **options)  # type: ignore[arg-type]
    application = ApplicationRepository(session).get(loan.application_id)
    assert application is not None
    application.state = "APPROVED"
    session.flush()
    return loan, application


def schedule_rows(session: Session, loan_id: str) -> list[tuple[str, ...]]:
    rows = ScheduleRepository(session).list_instalments(loan_id)
    return [
        tuple(str(getattr(row, column.name)) for column in row.__table__.columns) for row in rows
    ]


def audit_rows(session: Session) -> list[dict[str, object]]:
    result = session.execute(text("SELECT * FROM audit_log ORDER BY id"))
    return [dict(row._mapping) for row in result]


def count(session: Session, table: str) -> int:
    return int(session.execute(text(f"SELECT count(*) FROM {table}")).scalar_one())


# ---- AC1 --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amount", "source"),
    [
        ("100000.00", "NEFT-STUB"),
        ("250000.00", FundingSource.RTGS_STUB),
        ("999999.99", "IMPS-STUB"),
        ("50000.00", "NEFT-STUB"),
    ],
)
def test_disburse_records_the_full_release(
    service: DisbursementService,
    session: Session,
    amount: str,
    source: FundingSource | str,
) -> None:
    loan, _ = approved(session, amount=Decimal(amount))
    before = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=2)
    result = service.disburse(loan.id, source, OPS)
    after = datetime.now(UTC).replace(tzinfo=None) + timedelta(seconds=2)
    stored = DisbursementRepository(session).get_for_loan(loan.id)
    assert stored is result
    assert stored.loan_id == loan.id
    assert stored.released_amount == Decimal(amount)
    assert str(stored.released_amount) == amount
    assert stored.funding_source == str(getattr(source, "value", source))
    assert (stored.operator_id, stored.business_date) == ("u-operations", TODAY)
    assert before <= stored.disbursed_at <= after
    assert re.fullmatch(r"DSB-\d{6}", stored.id)
    assert stored.reference == f"{stored.funding_source}-{stored.id.removeprefix('DSB-')}"


def test_references_and_ids_are_unique_across_disbursements(
    service: DisbursementService, session: Session
) -> None:
    made = []
    for source in ("NEFT-STUB", "RTGS-STUB", "IMPS-STUB", "NEFT-STUB"):
        loan, _ = approved(session)
        made.append(service.disburse(loan.id, source, OPS))
    assert len({d.id for d in made}) == 4
    assert len({d.reference for d in made}) == 4
    assert [d.reference.rsplit("-", 1)[0] for d in made] == [
        "NEFT-STUB",
        "RTGS-STUB",
        "IMPS-STUB",
        "NEFT-STUB",
    ]


def test_an_explicit_amount_equal_to_the_approved_amount_is_accepted(
    service: DisbursementService, session: Session
) -> None:
    loan, _ = approved(session, amount=Decimal("250000.00"))
    result = service.disburse(loan.id, "NEFT-STUB", OPS, amount=Decimal("250000.00"))
    assert result.released_amount == Decimal("250000.00")
    assert service.disburse(approved(session)[0].id, "NEFT-STUB", OPS, amount=Decimal("100000.0"))


def test_disburse_audits_the_operator_and_the_loan(
    service: DisbursementService, session: Session
) -> None:
    loan, _ = approved(session)
    result = service.disburse(loan.id, "NEFT-STUB", OPS)
    (entry,) = audit_rows(session)
    assert entry["action"] == "LOAN_DISBURSED"
    assert (entry["actor_id"], entry["actor_role"]) == ("u-operations", "OPERATIONS")
    assert (entry["entity"], entry["entity_id"]) == ("loan", loan.id)
    assert str(entry["business_date"]) == "2027-01-10"
    assert entry["policy_version"] == loan.policy_version
    assert "100000.00" in str(entry["summary"])
    assert result.reference in str(entry["summary"])
    assert not re.search(r"\b\d{12}\b|\b[A-Z]{5}\d{4}[A-Z]\b", json.dumps(entry, default=str))


class RecordingRail:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Money, str]] = []

    def send(self, loan_id: str, amount: Money, funding_source: str) -> str:
        self.calls.append((loan_id, amount, funding_source))
        return "ACK-FROM-FAKE-RAIL"


def test_the_rail_is_called_once_with_the_release_and_its_ack_is_audited(
    session: Session,
) -> None:
    seed_prerequisites(session)
    ClockService(session).initialise(TODAY)
    rail = RecordingRail()
    loan, _ = approved(session, amount=Decimal("75000.50"))
    DisbursementService(session, rail=rail).disburse(loan.id, "IMPS-STUB", OPS)
    assert rail.calls == [(loan.id, Decimal("75000.50"), "IMPS-STUB")]
    assert "ACK-FROM-FAKE-RAIL" in str(audit_rows(session)[0]["summary"])


def test_a_refused_disbursement_never_reaches_the_rail(session: Session) -> None:
    seed_prerequisites(session)
    ClockService(session).initialise(TODAY)
    rail = RecordingRail()
    loan, _ = approved(session)
    with pytest.raises(ValidationError):
        DisbursementService(session, rail=rail).disburse(loan.id, "SWIFT", OPS)
    assert rail.calls == []


# ---- AC2 --------------------------------------------------------------------------------


def assert_untouched(
    session: Session, loan: Loan, application: Application, snapshot: object
) -> None:
    session.refresh(loan)
    session.refresh(application)
    assert (loan.state, loan.disbursed_on, application.state) == ("APPROVED", None, "APPROVED")
    assert count(session, "disbursements") == 0
    assert audit_rows(session) == []
    assert ApplicationRepository(session).list_history(application.id) == []
    assert schedule_rows(session, loan.id) == snapshot


@pytest.mark.parametrize(
    "source", ["SWIFT", "", "neft-stub", "NEFT_STUB", "NEFT", "NEFT-STUB ", "RTGS", "ACH-STUB"]
)
def test_invalid_funding_sources_are_refused(
    service: DisbursementService, session: Session, source: str
) -> None:
    loan, application = approved(session)
    snapshot = schedule_rows(session, loan.id)
    with pytest.raises(ValidationError):
        service.disburse(loan.id, source, OPS)
    assert_untouched(session, loan, application, snapshot)


@pytest.mark.parametrize(
    "amount",
    ["100000.01", "100001.00", "999999.99", "99999.99", "0.01", "0.00", "-100000.00"],
)
def test_amounts_other_than_the_approved_amount_are_refused(
    service: DisbursementService, session: Session, amount: str
) -> None:
    loan, application = approved(session)
    snapshot = schedule_rows(session, loan.id)
    with pytest.raises(ValidationError):
        service.disburse(loan.id, "NEFT-STUB", OPS, amount=Decimal(amount))
    assert_untouched(session, loan, application, snapshot)


@pytest.mark.parametrize("amount", [100000.0, 100000])
def test_non_decimal_amounts_are_refused(
    service: DisbursementService, session: Session, amount: object
) -> None:
    loan, application = approved(session)
    snapshot = schedule_rows(session, loan.id)
    with pytest.raises(ValidationError):
        service.disburse(loan.id, "NEFT-STUB", OPS, amount=amount)  # type: ignore[arg-type]
    assert_untouched(session, loan, application, snapshot)


def test_every_stub_rail_is_accepted(service: DisbursementService, session: Session) -> None:
    assert {source.value for source in FundingSource} == {"NEFT-STUB", "RTGS-STUB", "IMPS-STUB"}
    for source in FundingSource:
        loan, _ = approved(session)
        assert service.disburse(loan.id, source.value, OPS).funding_source == source.value


# ---- AC3 --------------------------------------------------------------------------------


def test_disbursement_activates_the_loan_and_the_application(
    service: DisbursementService, session: Session
) -> None:
    loan, application = approved(session)
    figures = (
        loan.approved_amount,
        loan.emi,
        loan.total_interest,
        loan.total_payable,
        loan.outstanding_principal,
        loan.outstanding_interest,
        loan.dpd,
        loan.bucket,
        loan.annual_rate,
        loan.tenure_months,
    )
    snapshot = schedule_rows(session, loan.id)
    assert len(snapshot) == 12
    stamp = loan.updated_at
    service.disburse(loan.id, "NEFT-STUB", OPS)
    session.refresh(loan)
    session.refresh(application)
    assert (loan.state, loan.disbursed_on, application.state) == ("ACTIVE", TODAY, "ACTIVE")
    assert loan.updated_at > stamp
    history = [
        (h.from_state, h.to_state, h.actor_id, h.business_date)
        for h in ApplicationRepository(session).list_history(application.id)
    ]
    assert history == [
        ("APPROVED", "DISBURSED", "u-operations", TODAY),
        ("DISBURSED", "ACTIVE", "u-operations", TODAY),
    ]
    assert schedule_rows(session, loan.id) == snapshot
    assert (
        loan.approved_amount,
        loan.emi,
        loan.total_interest,
        loan.total_payable,
        loan.outstanding_principal,
        loan.outstanding_interest,
        loan.dpd,
        loan.bucket,
        loan.annual_rate,
        loan.tenure_months,
    ) == figures
    assert count(session, "instalment_payments") == 0
    assert count(session, "repayments") == 0
    assert len(audit_rows(session)) == 1


def test_the_schedule_stays_anchored_on_the_approval_date(
    service: DisbursementService, session: Session
) -> None:
    loan, _ = approved(session, amount=Decimal("60000.00"), months=6)
    snapshot = schedule_rows(session, loan.id)
    ClockService(session).advance(5)
    result = service.disburse(loan.id, "IMPS-STUB", OPS)
    session.refresh(loan)
    assert (loan.disbursed_on, loan.approved_on) == (date(2027, 1, 15), TODAY)
    assert result.business_date == date(2027, 1, 15)
    assert schedule_rows(session, loan.id) == snapshot
    assert [str(i.due_date) for i in ScheduleRepository(session).list_instalments(loan.id)] == [
        "2027-02-10",
        "2027-03-10",
        "2027-04-10",
        "2027-05-10",
        "2027-06-10",
        "2027-07-10",
    ]


def test_disbursing_one_loan_leaves_the_others_alone(
    service: DisbursementService, session: Session
) -> None:
    first, first_app = approved(session)
    second, second_app = approved(session)
    service.disburse(first.id, "NEFT-STUB", OPS)
    session.refresh(second)
    session.refresh(second_app)
    assert (second.state, second.disbursed_on, second_app.state) == ("APPROVED", None, "APPROVED")
    assert DisbursementRepository(session).get_for_loan(second.id) is None
    assert first_app.id != second_app.id


# ---- AC4 --------------------------------------------------------------------------------


def test_a_second_disbursement_is_an_invalid_state_transition(
    service: DisbursementService, session: Session
) -> None:
    loan, application = approved(session)
    first = service.disburse(loan.id, "NEFT-STUB", OPS)
    audits = len(audit_rows(session))
    history = len(ApplicationRepository(session).list_history(application.id))
    with pytest.raises(InvalidStateTransitionError) as caught:
        service.disburse(loan.id, "NEFT-STUB", OPS)
    assert caught.value.code == "INVALID_STATE"
    for source in ("RTGS-STUB", "IMPS-STUB"):
        with pytest.raises(InvalidStateTransitionError):
            service.disburse(loan.id, source, OPS)
    assert count(session, "disbursements") == 1
    kept = DisbursementRepository(session).get_for_loan(loan.id)
    assert kept is not None
    assert (kept.id, kept.reference) == (first.id, first.reference)
    assert len(audit_rows(session)) == audits
    assert len(ApplicationRepository(session).list_history(application.id)) == history
    session.refresh(loan)
    session.refresh(application)
    assert (loan.state, application.state) == ("ACTIVE", "ACTIVE")


def test_a_closed_loan_cannot_be_disbursed(service: DisbursementService, session: Session) -> None:
    closed, _ = make_scheduled_loan(session, state="CLOSED")
    with pytest.raises(InvalidStateTransitionError):
        service.disburse(closed.id, "NEFT-STUB", OPS)
    assert DisbursementRepository(session).get_for_loan(closed.id) is None


def test_an_unknown_loan_is_not_found(service: DisbursementService) -> None:
    with pytest.raises(NotFoundError):
        service.disburse("LN-999999", "NEFT-STUB", OPS)


def test_state_is_checked_before_the_funding_source(
    service: DisbursementService, session: Session
) -> None:
    loan, _ = approved(session)
    service.disburse(loan.id, "NEFT-STUB", OPS)
    with pytest.raises(InvalidStateTransitionError):
        service.disburse(loan.id, "SWIFT", OPS)
    assert count(session, "disbursements") == 1
