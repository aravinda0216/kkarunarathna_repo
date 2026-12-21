"""E10-S2 AC1-AC4 / F202-F205: portfolio totals and the filtered audit log."""

from datetime import date
from decimal import Decimal
from typing import Any, TypedDict

import pytest
from sqlalchemy.orm import Session

from src.repository.models.loan import Loan
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.service.portfolio_service import PortfolioService
from src.types.enums import AuditAction, Role
from src.types.errors import ValidationError
from tests.factories.applications import seed_prerequisites
from tests.factories.loans import make_scheduled_loan, pay_instalment

ZERO = Decimal("0.00")
BUCKETS = ["CURRENT", "DPD_30", "DPD_60", "DPD_90", "NPA"]
TODAY = date(2027, 3, 1)


class ProductRef(TypedDict):
    product_code: str
    product_name: str


PERSONAL = ProductRef(product_code="PERSONAL", product_name="Personal Loan")
VEHICLE = ProductRef(product_code="VEHICLE", product_name="Vehicle Loan")
EDUCATION = ProductRef(product_code="EDUCATION", product_name="Education Loan")


@pytest.fixture
def service(session: Session) -> PortfolioService:
    seed_prerequisites(session)
    ClockService(session).initialise(TODAY)
    return PortfolioService(session)


def loan(
    session: Session,
    amount: str,
    outstanding: str,
    product: ProductRef,
    bucket: str,
    dpd: int,
    **options: Any,
) -> Loan:
    made, _ = make_scheduled_loan(
        session,
        amount=Decimal(amount),
        outstanding=Decimal(outstanding),
        bucket=bucket,
        dpd=dpd,
        schedule=False,
        **product,
        **options,
    )
    return made


def summary(service: PortfolioService) -> dict[str, Any]:
    view = service.portfolio()
    return {
        "active": view.active_loan_count,
        "total": view.total_outstanding_principal,
        "overdue": view.total_overdue,
        "products": {
            p.product_code: (p.loan_count, p.outstanding_principal) for p in view.by_product
        },
        "buckets": [
            (b.bucket.value, b.loan_count, b.outstanding_principal) for b in view.by_bucket
        ],
    }


# ---- AC1 --------------------------------------------------------------------------------


def test_an_empty_portfolio_has_five_zero_buckets(service: PortfolioService) -> None:
    view = service.portfolio()
    assert view.business_date == TODAY
    assert view.active_loan_count == 0
    assert view.total_outstanding_principal == ZERO
    assert view.total_overdue == ZERO
    assert view.by_product == []
    assert [(b.bucket.value, b.loan_count, b.outstanding_principal) for b in view.by_bucket] == [
        (name, 0, ZERO) for name in BUCKETS
    ]


def test_portfolio_groups_by_product_and_bucket(
    service: PortfolioService, session: Session
) -> None:
    loan(session, "100000.00", "100000.00", PERSONAL, "CURRENT", 0)
    loan(session, "50000.00", "50000.00", PERSONAL, "CURRENT", 0)
    loan(session, "200000.00", "200000.00", VEHICLE, "NPA", 120)
    result = summary(service)
    assert result["active"] == 3
    assert result["total"] == Decimal("350000.00")
    assert result["products"] == {
        "PERSONAL": (2, Decimal("150000.00")),
        "VEHICLE": (1, Decimal("200000.00")),
    }
    assert result["buckets"] == [
        ("CURRENT", 2, Decimal("150000.00")),
        ("DPD_30", 0, ZERO),
        ("DPD_60", 0, ZERO),
        ("DPD_90", 0, ZERO),
        ("NPA", 1, Decimal("200000.00")),
    ]
    names = {p.product_code: p.product_name for p in service.portfolio().by_product}
    assert names == {"PERSONAL": "Personal Loan", "VEHICLE": "Vehicle Loan"}


def test_outstanding_principal_not_the_approved_amount_is_summed(
    service: PortfolioService, session: Session
) -> None:
    loan(session, "100000.00", "100000.00", PERSONAL, "CURRENT", 0)
    loan(session, "50000.00", "50000.00", PERSONAL, "CURRENT", 0)
    loan(session, "200000.00", "200000.00", VEHICLE, "NPA", 120)
    loan(session, "80000.00", "75000.50", EDUCATION, "DPD_60", 45)
    loan(session, "20000.00", "12345.67", PERSONAL, "DPD_30", 10)
    loan(session, "100000.00", "99999.99", VEHICLE, "DPD_90", 75)
    result = summary(service)
    assert result["active"] == 6
    assert result["total"] == Decimal("537346.16")
    assert result["products"] == {
        "PERSONAL": (3, Decimal("162345.67")),
        "VEHICLE": (2, Decimal("299999.99")),
        "EDUCATION": (1, Decimal("75000.50")),
    }
    assert result["buckets"] == [
        ("CURRENT", 2, Decimal("150000.00")),
        ("DPD_30", 1, Decimal("12345.67")),
        ("DPD_60", 1, Decimal("75000.50")),
        ("DPD_90", 1, Decimal("99999.99")),
        ("NPA", 1, Decimal("200000.00")),
    ]
    assert [p.product_code for p in service.portfolio().by_product] == [
        "EDUCATION",
        "PERSONAL",
        "VEHICLE",
    ]


def test_money_is_exact_decimal_and_serialises_as_strings(
    service: PortfolioService, session: Session
) -> None:
    for _ in range(100):
        loan(session, "1000.00", "0.01", PERSONAL, "CURRENT", 0)
    view = service.portfolio()
    assert view.total_outstanding_principal == Decimal("1.00")
    assert view.by_bucket[0].outstanding_principal == Decimal("1.00")
    assert view.by_product[0].outstanding_principal == Decimal("1.00")
    dumped = view.model_dump(mode="json")
    assert dumped["total_outstanding_principal"] == "1.00"
    assert dumped["total_overdue"] == "0.00"
    assert dumped["business_date"] == "2027-03-01"
    assert [b["bucket"] for b in dumped["by_bucket"]] == BUCKETS


def test_portfolio_is_read_only(service: PortfolioService, session: Session) -> None:
    loan(session, "100000.00", "100000.00", PERSONAL, "CURRENT", 0)
    session.flush()
    service.portfolio()
    assert not session.dirty
    assert not session.new


# ---- AC2: total_overdue -----------------------------------------------------------------


def overdue_at(service: PortfolioService, session: Session, day: date) -> Decimal:
    ClockService(session).initialise(day)
    session.flush()
    return service.portfolio().total_overdue


def test_total_overdue_uses_the_strict_due_before_boundary(
    service: PortfolioService, session: Session
) -> None:
    make_scheduled_loan(session)
    assert overdue_at(service, session, date(2027, 3, 1)) == Decimal("17769.76")
    for day, expected in (
        (date(2027, 1, 14), ZERO),
        (date(2027, 1, 15), ZERO),
        (date(2027, 1, 16), Decimal("8884.88")),
        (date(2027, 2, 15), Decimal("8884.88")),
        (date(2027, 2, 16), Decimal("17769.76")),
        (date(2027, 3, 15), Decimal("17769.76")),
        (date(2027, 3, 16), Decimal("26654.64")),
    ):
        assert overdue_at(service, session, day) == expected, day


def test_total_overdue_follows_payments_component_wise(
    service: PortfolioService, session: Session
) -> None:
    _, instalments = make_scheduled_loan(session)
    assert instalments[1].interest == Decimal("921.15")
    pay_instalment(session, instalments[0], "1000.00", "0.00")
    assert overdue_at(service, session, TODAY) == Decimal("16769.76")
    pay_instalment(session, instalments[0], "0.00", "7884.88")
    assert overdue_at(service, session, TODAY) == Decimal("8884.88")
    pay_instalment(session, instalments[1], "0.00", "8884.88")
    assert overdue_at(service, session, TODAY) == Decimal("921.15")


def test_total_overdue_sums_loans_and_ignores_inactive_ones(
    service: PortfolioService, session: Session
) -> None:
    _, first = make_scheduled_loan(session)
    pay_instalment(session, first[0], str(first[0].interest), str(first[0].principal))
    pay_instalment(session, first[1], "0.00", "8884.88")
    second, second_instalments = make_scheduled_loan(
        session, amount=Decimal("60000.00"), months=6, **VEHICLE
    )
    assert overdue_at(service, session, TODAY) == Decimal("21626.95")
    make_scheduled_loan(session, state="CLOSED", amount=Decimal("300000.00"), months=24)
    approved, _ = make_scheduled_loan(session, state="APPROVED", amount=Decimal("300000.00"))
    assert overdue_at(service, session, TODAY) == Decimal("21626.95")
    pay_instalment(session, second_instalments[0], "600.00", "0.00")
    assert overdue_at(service, session, TODAY) == Decimal("21026.95")
    approved.state = "ACTIVE"
    session.flush()
    assert overdue_at(service, session, TODAY) > Decimal("21026.95")
    assert second.state == "ACTIVE"


# ---- AC3: exclusions --------------------------------------------------------------------


def test_closed_and_approved_loans_change_nothing(
    service: PortfolioService, session: Session
) -> None:
    loan(session, "100000.00", "100000.00", PERSONAL, "CURRENT", 0)
    loan(session, "200000.00", "200000.00", VEHICLE, "NPA", 120)
    base = summary(service)
    assert base["active"] == 2
    assert base["total"] == Decimal("300000.00")
    closed = loan(session, "50000.00", "12345.00", PERSONAL, "DPD_30", 12, state="CLOSED")
    approved = loan(session, "250000.00", "250000.00", VEHICLE, "CURRENT", 0, state="APPROVED")
    loan(session, "70000.00", "0.00", PERSONAL, "NPA", 200, state="CLOSED")
    loan(session, "10000.00", "10000.00", PERSONAL, "CURRENT", 0, state="APPROVED")
    assert summary(service) == base
    approved.state = "ACTIVE"
    session.flush()
    now = summary(service)
    assert (now["active"], now["total"]) == (3, Decimal("550000.00"))
    assert now["buckets"][0] == ("CURRENT", 2, Decimal("350000.00"))
    closed.state = "ACTIVE"
    session.flush()
    now = summary(service)
    assert (now["active"], now["total"]) == (4, Decimal("562345.00"))
    assert now["buckets"][1] == ("DPD_30", 1, Decimal("12345.00"))


# ---- AC4: audit log ---------------------------------------------------------------------

D1, D2, D3 = date(2027, 1, 10), date(2027, 1, 15), date(2027, 1, 20)
PLAN = [
    (D1, "u-policy-manager", "POLICY_MANAGER", "POLICY_PUBLISHED", "policy_version", "2"),
    (D1, "u-underwriter", "UNDERWRITER", "DOCUMENT_VERIFIED", "document", "DOC-000001"),
    (D1, "u-operations", "OPERATIONS", "EOD_RUN", "business_date", "2027-01-10"),
    (D2, "u-policy-manager", "POLICY_MANAGER", "POLICY_PUBLISHED", "policy_version", "3"),
    (D2, "u-underwriter", "UNDERWRITER", "DOCUMENT_VERIFIED", "document", "DOC-000002"),
    (D2, "u-underwriter", "UNDERWRITER", "DOCUMENT_REJECTED", "document", "DOC-000003"),
    (D2, "u-operations", "OPERATIONS", "LOAN_DISBURSED", "loan", "LN-000001"),
    (D3, "u-policy-manager", "POLICY_MANAGER", "POLICY_PUBLISHED", "policy_version", "4"),
    (D3, "u-admin", "ADMIN", "DECISION_OVERRIDDEN", "application", "APP-000001"),
    (D3, "u-operations", "OPERATIONS", "EOD_RUN", "business_date", "2027-01-20"),
]


@pytest.fixture
def entries(service: PortfolioService, session: Session) -> list[str]:
    audit = AuditService(session)
    ids = []
    for day, actor, role, action, entity, entity_id in PLAN:
        ClockService(session).initialise(day)
        entry = audit.record(
            actor, Role(role), AuditAction(action), entity, entity_id, f"{action} ABCDE1234F", None
        )
        ids.append(entry.id)
    return ids


def pick(ids: list[str], *numbers: int) -> list[str]:
    return [ids[n - 1] for n in numbers]


def ids_of(page: Any) -> list[str]:
    return [item.id for item in page.items]


def test_audit_log_is_newest_first_with_a_total(
    service: PortfolioService, entries: list[str]
) -> None:
    page = service.audit_log()
    assert entries == [f"AUD-{n:06d}" for n in range(1, 11)]
    assert ids_of(page) == pick(entries, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1)
    assert (page.total, page.limit, page.offset) == (10, 50, 0)


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"action": "POLICY_PUBLISHED"}, (8, 4, 1)),
        ({"action": "DOCUMENT_VERIFIED"}, (5, 2)),
        ({"action": "EOD_RUN"}, (10, 3)),
        ({"entity": "document"}, (6, 5, 2)),
        ({"actor_id": "u-underwriter"}, (6, 5, 2)),
        ({"actor_id": "u-operations"}, (10, 7, 3)),
        ({"entity": "document", "actor_id": "u-underwriter"}, (6, 5, 2)),
        ({"action": "EOD_RUN", "actor_id": "u-operations"}, (10, 3)),
        ({"action": "POLICY_PUBLISHED", "actor_id": "u-admin"}, ()),
        ({"from_date": D2}, (10, 9, 8, 7, 6, 5, 4)),
        ({"to_date": D2}, (7, 6, 5, 4, 3, 2, 1)),
        ({"from_date": D2, "to_date": D2}, (7, 6, 5, 4)),
        ({"from_date": D1, "to_date": D1}, (3, 2, 1)),
        ({"from_date": D3}, (10, 9, 8)),
        ({"from_date": date(2027, 1, 11), "to_date": date(2027, 1, 14)}, ()),
        ({"action": "POLICY_PUBLISHED", "from_date": D2}, (8, 4)),
        ({"action": "EOD_RUN", "to_date": D2}, (3,)),
        ({"entity": "loan"}, (7,)),
        ({"entity": "nothing"}, ()),
        ({"from_date": D3, "to_date": D1}, ()),
    ],
)
def test_audit_log_filters(
    service: PortfolioService,
    entries: list[str],
    filters: dict[str, Any],
    expected: tuple[int, ...],
) -> None:
    page = service.audit_log(**filters)
    assert ids_of(page) == pick(entries, *expected)
    assert page.total == len(expected)


@pytest.mark.parametrize(
    ("limit", "offset", "expected"),
    [
        (3, 0, (10, 9, 8)),
        (3, 3, (7, 6, 5)),
        (3, 9, (1,)),
        (3, 10, ()),
        (1, 4, (6,)),
        (200, 0, tuple(range(10, 0, -1))),
    ],
)
def test_audit_log_paging_keeps_the_filtered_total(
    service: PortfolioService,
    entries: list[str],
    limit: int,
    offset: int,
    expected: tuple[int, ...],
) -> None:
    page = service.audit_log(limit=limit, offset=offset)
    assert ids_of(page) == pick(entries, *expected)
    assert (page.total, page.limit, page.offset) == (10, limit, offset)


def test_audit_log_paging_within_a_filter(service: PortfolioService, entries: list[str]) -> None:
    page = service.audit_log(action="POLICY_PUBLISHED", limit=2, offset=1)
    assert ids_of(page) == pick(entries, 4, 1)
    assert page.total == 3


def test_audit_entries_are_views_with_masked_summaries(
    service: PortfolioService, entries: list[str]
) -> None:
    item = service.audit_log(limit=1).items[0]
    assert item.actor_name == "u-operations"
    assert item.action is AuditAction.EOD_RUN
    assert item.business_date == D3
    assert "ABCDE1234F" not in item.summary


def test_unknown_audit_actions_are_validation_errors(
    service: PortfolioService, entries: list[str]
) -> None:
    with pytest.raises(ValidationError):
        service.audit_log(action="NOT_AN_ACTION")
    assert service.audit_log().total == 10
