"""Application state transitions (system-design 3.2): one service owns every state change."""

from sqlalchemy.orm import Session

from src.repository.application_repository import ApplicationRepository
from src.repository.ids import IdSequenceRepository
from src.repository.models.application import Application, ApplicationStateHistory
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState
from src.types.identity import Actor
from src.types.state_machine import assert_transition

_HISTORY_PREFIX = "ASH"


class ApplicationStateService:
    def __init__(self, session: Session) -> None:
        self._applications = ApplicationRepository(session)
        self._ids = IdSequenceRepository(session)
        self._clock = ClockService(session)

    def transition(
        self, app: Application, to_state: ApplicationState, actor: Actor
    ) -> ApplicationStateHistory:
        """Move `app` to `to_state` and append the history row.

        Raises InvalidStateTransitionError, changing nothing, when the state machine does not
        allow the move.
        """
        from_state = ApplicationState(app.state)
        assert_transition(from_state, to_state)
        now = self._clock.now_utc()
        app.state = to_state.value
        app.updated_at = now
        return self._applications.add_history(
            ApplicationStateHistory(
                id=self._ids.next_id(_HISTORY_PREFIX),
                application_id=app.id,
                from_state=from_state.value,
                to_state=to_state.value,
                actor_id=actor.user_id,
                business_date=self._clock.today(),
                changed_at=now,
            )
        )
