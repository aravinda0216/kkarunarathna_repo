"""E7-S2 AC1, AC4 / F149, F152: loan tables, LoanRepository.list, one disbursement per loan."""

import itertools
import re
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Numeric, text
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from src.domain.repayment_rules import build_schedule
from src.repository.base import MoneyColumn
from src.repository.disbursement_repository import DisbursementRepository
from src.repository.loan_repository import LoanRepository
from src.repository.models.loan import (
    Disbursement,
    Instalment,
    InstalmentPayment,
    Loan,
    Repayment,
)
from src.repository.repayment_repository import RepaymentRepository
from src.types.views.loan_views import DisbursementView, RepaymentView
from tests.factories.applications import NOW, TODAY, make_application, next_id, seed_prerequisites
from tests.factories.loans import make_loan, make_repayment

MODELS = [Loan, Instalment, InstalmentPayment, Disbursement, Repayment]


@pytest.fixture
def db(session: Session) -> Session:
    seed_prerequisites(session)
    return session


@pytest.mark.parametrize("model", MODELS)
def test_orm_columns_match_the_migrated_table(db: Session, model: type) -> None:
    orm = {c.name for c in model.__table__.columns}  # type: ignore[attr-defined]
    migrated = {r[1] for r in db.execute(text(f"PRAGMA table_info({model.__tablename__})")).all()}  # type: ignore[attr-defined]
    assert orm == migrated


def test_money_is_decimal_and_never_float() -> None:
    columns = Loan.__table__.c
    for name in ("approved_amount", "emi", "total_interest", "total_payable"):
        assert isinstance(columns[name].type, MoneyColumn)
    assert isinstance(columns["outstanding_principal"].type, MoneyColumn)
    assert isinstance(columns["outstanding_interest"].type, MoneyColumn)
    rate = columns["annual_rate"].type
    assert isinstance(rate, Numeric)
    assert (rate.precision, rate.scale) == (5, 2)
    for model in MODELS:
        for column in model.__table__.columns:  # type: ignore[attr-defined]
            assert "FLOAT" not in str(column.type).upper()


def test_loan_round_trips_decimals(db: Session) -> None:
    loan = make_loan(
        db,
        outstanding_principal=Decimal("289041.90"),
        outstanding_interest=Decimal("6574.61"),
        bucket="NPA",
        dpd=140,
    )
    db.commit()
    db.expire_all()
    loaded = LoanRepository(db).get(loan.id)
    assert loaded is not None
    assert (loaded.approved_amount, loaded.annual_rate, loaded.emi) == (
        Decimal("300000.00"),
        Decimal("13.50"),
        Decimal("14333.10"),
    )
    assert (loaded.outstanding_principal, loaded.outstanding_interest) == (
        Decimal("289041.90"),
        Decimal("6574.61"),
    )
    assert isinstance(loaded.emi, Decimal)
    assert (loaded.bucket, loaded.state, loaded.dpd, loaded.approved_on) == (
        "NPA",
        "ACTIVE",
        140,
        date(2026, 5, 26),
    )
    assert re.fullmatch(r"LN-\d{6}", loaded.id)
    assert LoanRepository(db).get("LN-999999") is None
    twin = Loan(**{c.name: getattr(loaded, c.name) for c in Loan.__table__.columns})
    twin.id = next_id(db, "LN")
    twin.application_id = make_application(db).id
    assert LoanRepository(db).add(twin) is twin


def test_loan_defaults_apply_when_omitted(db: Session) -> None:
    from tests.factories.applications import make_application

    application = make_application(db)
    db.add(
        Loan(
            id=next_id(db, "LN"),
            application_id=application.id,
            applicant_id="u-applicant-1",
            product_code="PERSONAL",
            product_name="Personal Loan",
            policy_version=1,
            approved_amount=Decimal("1.00"),
            annual_rate=Decimal("1.00"),
            tenure_months=1,
            emi=Decimal("1.00"),
            total_interest=Decimal("0.00"),
            total_payable=Decimal("1.00"),
            outstanding_principal=Decimal("1.00"),
            outstanding_interest=Decimal("0.00"),
            state="APPROVED",
            approved_on=TODAY,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    db.flush()
    row = db.execute(text("SELECT dpd, bucket FROM loans")).one()
    assert tuple(row) == (0, "CURRENT")


def test_one_loan_per_application_and_no_float_money(db: Session) -> None:
    loan = make_loan(db)
    with pytest.raises(IntegrityError):
        make_loan(db, application_id=loan.application_id)
    db.rollback()
    seed_prerequisites(db)
    with pytest.raises(StatementError, match="not float"):
        make_loan(db, approved_amount=300000.5)
    db.rollback()


def _spec() -> list[tuple[str, str, str]]:
    return [
        ("ACTIVE", "CURRENT", "PERSONAL"),
        ("ACTIVE", "DPD_30", "PERSONAL"),
        ("ACTIVE", "NPA", "VEHICLE"),
        ("APPROVED", "CURRENT", "VEHICLE"),
        ("CLOSED", "CURRENT", "PERSONAL"),
        ("ACTIVE", "DPD_90", "EDUCATION"),
        ("ACTIVE", "CURRENT", "VEHICLE"),
    ]


def test_list_filters_by_any_combination(db: Session) -> None:
    rows = [(make_loan(db, state=s, bucket=b, product_code=p).id, s, b, p) for s, b, p in _spec()]
    repository = LoanRepository(db)
    combos = itertools.product(
        [None, ["ACTIVE"], ["ACTIVE", "APPROVED"], ("CLOSED",), {"APPROVED", "CLOSED"}],
        [None, ["CURRENT"], ["DPD_30", "DPD_90", "NPA"], {"CURRENT", "NPA"}, ["DPD_60"]],
        [None, "PERSONAL", "VEHICLE", "EDUCATION", "NOPE"],
    )
    for states, buckets, product in combos:
        expected = sorted(
            i
            for i, s, b, p in rows
            if (states is None or s in states)
            and (buckets is None or b in buckets)
            and (product is None or p == product)
        )
        got = sorted(
            loan.id
            for loan in repository.list(states=states, buckets=buckets, product_code=product)
        )
        assert got == expected, (states, buckets, product)
    assert len(repository.list()) == 7


def test_only_one_disbursement_per_loan(db: Session) -> None:
    first, second = make_loan(db), make_loan(db)
    repository = DisbursementRepository(db)

    def build(loan_id: str, reference: str, source: str = "NEFT-STUB") -> Disbursement:
        return Disbursement(
            id=next_id(db, "DSB"),
            loan_id=loan_id,
            released_amount=Decimal("300000.00"),
            funding_source=source,
            reference=reference,
            operator_id="u-operations",
            business_date=TODAY,
            disbursed_at=NOW,
        )

    repository.add(build(first.id, "NEFT-STUB-000001"))
    db.commit()
    with pytest.raises(IntegrityError):
        repository.add(build(first.id, "NEFT-STUB-000002"))
    db.rollback()
    with pytest.raises(IntegrityError):
        db.execute(
            text(
                "INSERT INTO disbursements (id, loan_id, released_amount, funding_source, "
                "reference, "
                f"operator_id, business_date, disbursed_at) VALUES ('DSB-900001', '{first.id}', "
                "'1.00', 'NEFT-STUB', 'NEFT-STUB-900001', 'u-operations', '2026-12-12', "
                "'2026-12-12T00:00:00')"
            )
        )
    db.rollback()
    with pytest.raises(IntegrityError):
        repository.add(build(second.id, "NEFT-STUB-000001"))
    db.rollback()
    with pytest.raises(IntegrityError):
        repository.add(build(second.id, "BANK-000003", "BANK"))
    db.rollback()
    repository.add(build(second.id, "RTGS-STUB-000002", "RTGS-STUB"))
    db.commit()
    assert db.execute(text("SELECT COUNT(*) FROM disbursements")).scalar() == 2
    found = repository.get_for_loan(second.id)
    assert found is not None
    assert found.reference == "RTGS-STUB-000002"
    assert repository.get_for_loan("LN-999999") is None
    assert DisbursementView.model_validate(found).funding_source.value == "RTGS-STUB"


def test_repayments_are_listed_newest_first_with_a_view(db: Session) -> None:
    loan = make_loan(db)
    repository = RepaymentRepository(db)
    first = make_repayment(db, loan.id, Decimal("100.00"))
    later = Repayment(
        id=next_id(db, "RPY"),
        loan_id=loan.id,
        amount=Decimal("50.00"),
        interest_allocated=Decimal("10.00"),
        principal_allocated=Decimal("40.00"),
        posted_by="u-operations",
        posted_by_role="OPERATIONS",
        business_date=TODAY,
        posted_at=NOW.replace(hour=11),
    )
    assert repository.add(later) is later
    assert [r.id for r in repository.list_for_loan(loan.id)] == [later.id, first.id]
    assert repository.list_for_loan("LN-999999") == []
    db.commit()
    db.expire_all()
    view = RepaymentView.model_validate(repository.list_for_loan(loan.id)[0])
    assert (view.amount, view.excess_to_principal, view.posted_by_role.value) == (
        Decimal("50.00"),
        Decimal("0.00"),
        "OPERATIONS",
    )


def test_instalment_matches_the_data_models_example(db: Session) -> None:
    loan = make_loan(db)
    line = build_schedule(Decimal("100000.00"), Decimal("12.00"), 12, date(2026, 12, 12))[0]
    db.add(Instalment(id=next_id(db, "INS"), loan_id=loan.id, **line.model_dump()))
    db.commit()
    db.expire_all()
    stored = db.query(Instalment).one()
    assert (stored.instalment_no, stored.due_date, stored.opening_balance) == (
        1,
        date(2027, 1, 12),
        Decimal("100000.00"),
    )
    assert (stored.emi, stored.principal, stored.interest, stored.closing_balance) == (
        Decimal("8884.88"),
        Decimal("7884.88"),
        Decimal("1000.00"),
        Decimal("92115.12"),
    )
