"""Days past due, delinquency buckets and the end-of-day job (E8-S1, BR-13)."""

from datetime import date, datetime
from typing import cast

from sqlalchemy.orm import Session

from src.domain import delinquency_rules, repayment_rules
from src.repository.models.loan import Loan
from src.service.audit_service import AuditService
from src.service.authorization import require_role
from src.service.clock_service import ClockService
from src.service.loan_query_service import LoanQueryService
from src.types.enums import AuditAction, Bucket, Role
from src.types.identity import Actor
from src.types.views.operations_views import BucketChange, BucketCounts, EodResult

_EOD_ENTITY = "business_date"


class DelinquencyService:
    def __init__(self, session: Session) -> None:
        self._queries = LoanQueryService(session)
        self._clock = ClockService(session)
        self._audit = AuditService(session)

    def dpd(self, loan: Loan, business_date: date) -> int:
        """Days from the oldest unpaid instalment's due date to `business_date` (0 if none).

        Only instalments due strictly before `business_date` count, and "unpaid" is the
        component-wise rule of AMD-002 (`delinquency_rules.days_past_due`).
        """
        return delinquency_rules.days_past_due(self._queries.progress(loan.id), business_date)

    def bucket_for(self, dpd: int) -> Bucket:
        """BR-13 bucket for `dpd` (`delinquency_rules.bucket_for`)."""
        return delinquency_rules.bucket_for(dpd)

    def run_eod(self, actor: Actor) -> EodResult:
        """Recompute dpd and bucket of every ACTIVE loan, record the run and audit it.

        Raises ForbiddenError unless the actor holds the OPERATIONS role.
        """
        require_role(actor, Role.OPERATIONS)
        business_date = self._clock.today()
        loans = self._queries.active_loans()
        counts = dict.fromkeys(Bucket, 0)
        changes: list[BucketChange] = []
        for loan in loans:
            progress = self._queries.progress(loan.id)
            dpd = delinquency_rules.days_past_due(progress, business_date)
            bucket = self.bucket_for(dpd)
            previous = Bucket(loan.bucket)
            if bucket is not previous:
                changes.append(
                    BucketChange(loan_id=loan.id, from_bucket=previous, to_bucket=bucket, dpd=dpd)
                )
            interest = repayment_rules.outstanding_interest(progress, business_date)
            if (loan.dpd, loan.bucket, loan.outstanding_interest) != (dpd, bucket.value, interest):
                loan.dpd = dpd
                loan.bucket = bucket.value
                loan.outstanding_interest = interest
                loan.updated_at = self._clock.now_utc()
            counts[bucket] += 1
        self._clock.record_eod_run()
        result = EodResult(
            business_date=business_date,
            loans_processed=len(loans),
            bucket_changes=len(changes),
            changes=changes,
            counts_by_bucket=BucketCounts(**{b.value: n for b, n in counts.items()}),
            last_eod_run_at=cast(datetime, self._clock.view().last_eod_run_at),
        )
        self._audit.record(
            actor.user_id,
            actor.role,
            AuditAction.EOD_RUN,
            _EOD_ENTITY,
            business_date.isoformat(),
            f"End of day: {result.loans_processed} loans, {result.bucket_changes} bucket changes",
            None,
            changes=result.counts_by_bucket.model_dump(mode="json"),
        )
        return result
