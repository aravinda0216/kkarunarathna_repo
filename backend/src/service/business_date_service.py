"""Advancing the business date: role check, move and BUSINESS_DATE_ADVANCED audit in one call."""

from sqlalchemy.orm import Session

from src.service.audit_service import AuditService
from src.service.authorization import require_any_role
from src.service.clock_service import ClockService
from src.types.enums import AuditAction, Role
from src.types.identity import Actor
from src.types.views.clock_views import BusinessDateView

_ENTITY = "business_date"


class BusinessDateService:
    def __init__(self, session: Session) -> None:
        self._clock = ClockService(session)
        self._audit = AuditService(session)

    def advance(self, days: int, actor: Actor) -> BusinessDateView:
        """Move the date forward by `days` and audit before/after. EOD is not run.

        Raises ForbiddenError unless OPERATIONS or ADMIN, and ValidationError for days outside
        1..366; nothing is written in either case.
        """
        require_any_role(actor, Role.OPERATIONS, Role.ADMIN)
        before = self._clock.today()
        after = self._clock.advance(days)
        self._audit.record(
            actor.user_id,
            actor.role,
            AuditAction.BUSINESS_DATE_ADVANCED,
            _ENTITY,
            after.isoformat(),
            f"Business date advanced by {days} days from {before} to {after}",
            None,
            changes={
                "before": {"business_date": before.isoformat()},
                "after": {"business_date": after.isoformat()},
            },
        )
        return self._clock.view()
