"""Application state transitions (system-design 3.2): one service owns every state change.

It is also the only writer of the state history and of `applications.resume_state`, the
state to return to when leaving DOCS_PENDING (data-models), so the two can never disagree.
"""

from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.ids import IdSequenceRepository
from src.repository.models.application import Application, ApplicationStateHistory
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState
from src.types.errors import InvalidStateTransitionError
from src.types.identity import Actor
from src.types.state_machine import assert_transition

_HISTORY_PREFIX = "ASH"
_PENDING = ApplicationState.DOCS_PENDING


class ApplicationStateService:
    def __init__(self, session: Session) -> None:
        self._applications = ApplicationRepository(session)
        self._ids = IdSequenceRepository(session)
        self._clock = ClockService(session)

    def record_submitted(self, app: Application, actor: Actor) -> ApplicationStateHistory:
        """Append the initial history row (no previous state) for a just-created application."""
        if app.state != ApplicationState.SUBMITTED:
            raise InvalidStateTransitionError(
                f"Only a SUBMITTED application starts its history; {app.id} is {app.state}"
            )
        return self._append(app, None, ApplicationState.SUBMITTED, actor)

    def transition(
        self, app: Application, to_state: ApplicationState, actor: Actor
    ) -> ApplicationStateHistory:
        """Move `app` to `to_state` and append the history row.

        Entering DOCS_PENDING stores the state left as resume_state; any other move clears
        it. Raises InvalidStateTransitionError, changing nothing, when the state machine does
        not allow the move.
        """
        from_state = ApplicationState(app.state)
        assert_transition(from_state, to_state)
        app.resume_state = from_state.value if to_state is _PENDING else None
        app.state = to_state.value
        return self._append(app, from_state, to_state, actor)

    def resume(self, app: Application, actor: Actor) -> ApplicationStateHistory:
        """Leave DOCS_PENDING for the stored resume_state (E6-S1 AC4)."""
        if app.state != _PENDING or app.resume_state is None:
            raise InvalidStateTransitionError(f"{app.id} has no state to resume")
        return self.transition(app, ApplicationState(app.resume_state), actor)

    def _append(
        self,
        app: Application,
        from_state: ApplicationState | None,
        to_state: ApplicationState,
        actor: Actor,
    ) -> ApplicationStateHistory:
        now = self._clock.now_utc()
        app.updated_at = now
        return self._applications.add_history(
            ApplicationStateHistory(
                id=self._ids.next_id(_HISTORY_PREFIX),
                application_id=app.id,
                from_state=None if from_state is None else from_state.value,
                to_state=to_state.value,
                actor_id=actor.user_id,
                business_date=self._clock.today(),
                changed_at=now,
            )
        )
