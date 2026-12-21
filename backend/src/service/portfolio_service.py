"""Portfolio totals and the browsable audit log (E10-S2)."""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from src.domain import delinquency_rules
from src.repository.models.loan import Loan
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.service.loan_query_service import LoanQueryService
from src.types.enums import AuditAction, Bucket
from src.types.errors import ValidationError
from src.types.pagination import Page
from src.types.views.audit_views import AuditEntryView
from src.types.views.operations_views import BucketAggregate, PortfolioView, ProductAggregate

_ZERO = Decimal("0.00")


def _outstanding(loans: list[Loan]) -> Decimal:
    return sum((loan.outstanding_principal for loan in loans), _ZERO)


def _by_bucket(loans: list[Loan]) -> list[BucketAggregate]:
    members: dict[Bucket, list[Loan]] = {bucket: [] for bucket in Bucket}
    for loan in loans:
        members[Bucket(loan.bucket)].append(loan)
    return [
        BucketAggregate(
            bucket=bucket, loan_count=len(group), outstanding_principal=_outstanding(group)
        )
        for bucket, group in members.items()
    ]


def _by_product(loans: list[Loan]) -> list[ProductAggregate]:
    members: dict[str, list[Loan]] = {}
    for loan in loans:
        members.setdefault(loan.product_code, []).append(loan)
    return [
        ProductAggregate(
            product_code=code,
            product_name=group[0].product_name,
            loan_count=len(group),
            outstanding_principal=_outstanding(group),
        )
        for code, group in sorted(members.items())
    ]


class PortfolioService:
    def __init__(self, session: Session) -> None:
        self._queries = LoanQueryService(session)
        self._clock = ClockService(session)
        self._audit = AuditService(session)

    def portfolio(self) -> PortfolioView:
        """Totals over ACTIVE loans only: CLOSED and undisbursed APPROVED loans are excluded.

        Every bucket is always present, in the order of the Bucket enum. `total_overdue` is
        the unpaid principal and interest of instalments due strictly before the business
        date, computed with the same component-wise rule as delinquency (`delinquency_rules`).
        """
        business_date = self._clock.today()
        loans = self._queries.active_loans()
        return PortfolioView(
            business_date=business_date,
            active_loan_count=len(loans),
            total_outstanding_principal=_outstanding(loans),
            total_overdue=self._total_overdue(loans, business_date),
            by_product=_by_product(loans),
            by_bucket=_by_bucket(loans),
        )

    def audit_log(
        self,
        entity: str | None = None,
        actor_id: str | None = None,
        action: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
        *,
        entity_id: str | None = None,
    ) -> Page[AuditEntryView]:
        """Audit entries newest first; `total` counts every match, ignoring the page window."""
        try:
            parsed = None if action is None else AuditAction(action)
        except ValueError as error:
            raise ValidationError("Unknown audit action") from error
        items = self._audit.query(
            entity=entity,
            actor_id=actor_id,
            action=parsed,
            limit=limit,
            offset=offset,
            from_date=from_date,
            to_date=to_date,
            entity_id=entity_id,
        )
        total = self._audit.count(
            entity=entity,
            actor_id=actor_id,
            action=parsed,
            from_date=from_date,
            to_date=to_date,
            entity_id=entity_id,
        )
        return Page[AuditEntryView](items=items, total=total, limit=limit, offset=offset)

    def _total_overdue(self, loans: list[Loan], business_date: date) -> Decimal:
        return sum(
            (
                delinquency_rules.total_overdue(self._queries.progress(loan.id), business_date)
                for loan in loans
            ),
            _ZERO,
        )
