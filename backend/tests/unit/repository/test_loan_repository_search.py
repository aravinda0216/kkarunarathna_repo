"""VULN-H01/H02: LoanRepository.search filters, orders, pages and scopes in SQL."""

from datetime import date

import pytest
from sqlalchemy.orm import Session

from src.repository.loan_repository import LoanRepository
from src.repository.models.loan import Loan
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_loan


@pytest.fixture
def db(session: Session) -> Session:
    seed_prerequisites(session)
    return session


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


def _ids(loans: list[Loan]) -> list[str]:
    return [loan.id for loan in loans]


def test_search_orders_newest_approval_first_and_pages_with_total(db: Session) -> None:
    old = make_loan(db, approved_on=date(2026, 1, 1))
    first, second = (make_loan(db, approved_on=date(2026, 3, 1)) for _ in range(2))
    repository = LoanRepository(db)
    page, total = repository.search(limit=10, offset=0)
    assert (_ids(page), total) == ([second.id, first.id, old.id], 3)
    window, total = repository.search(limit=1, offset=1)
    assert (_ids(window), total) == ([first.id], 3)


def test_search_scopes_to_the_applicant_at_the_data_layer(db: Session) -> None:
    mine = make_loan(db, applicant_id="u-applicant-1")
    make_loan(db, applicant_id="u-applicant-2")
    repository = LoanRepository(db)
    assert repository.search(10, 0, applicant_id="u-applicant-1") == ([mine], 1)
    assert repository.search(10, 0, applicant_id="nobody") == ([], 0)
    assert repository.search(10, 0)[1] == 2


def test_search_filters_by_state_bucket_and_product(db: Session) -> None:
    rows = [(make_loan(db, state=s, bucket=b, product_code=p).id, s, b, p) for s, b, p in _spec()]
    repository = LoanRepository(db)
    page, total = repository.search(
        50, 0, states=["ACTIVE"], buckets=["CURRENT", "NPA"], product_code="VEHICLE"
    )
    expected = {
        i for i, s, b, p in rows if s == "ACTIVE" and b in {"CURRENT", "NPA"} and p == "VEHICLE"
    }
    assert {loan.id for loan in page} == expected
    assert total == len(expected) == 2


def test_search_needle_matches_id_application_id_or_applicant_name_case_insensitively(
    db: Session,
) -> None:
    one = make_loan(db, applicant_id="u-applicant-1")
    two = make_loan(db, applicant_id="u-applicant-2")
    repository = LoanRepository(db)
    assert repository.search(10, 0, needle=one.id.lower())[0] == [one]
    assert repository.search(10, 0, needle=two.application_id.upper())[0] == [two]
    assert repository.search(10, 0, needle="APPLICANT-2")[0] == [two]
    assert repository.search(10, 0, needle="applicant")[1] == 2
    assert repository.search(10, 0, needle="zzz")[1] == 0


@pytest.mark.parametrize("needle", ["%", "_", "\\", "' OR '1'='1", "u-applicant-1%"])
def test_search_needle_treats_like_wildcards_and_quotes_literally(db: Session, needle: str) -> None:
    make_loan(db)
    assert LoanRepository(db).search(10, 0, needle=needle) == ([], 0)
