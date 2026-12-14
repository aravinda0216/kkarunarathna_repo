"""Application state machine (data-models.md section 1.2, BRD 11.1)."""

from collections.abc import Mapping

from src.types.enums import ApplicationState as S
from src.types.errors import InvalidStateTransitionError

TRANSITIONS: Mapping[S, frozenset[S]] = {
    S.SUBMITTED: frozenset({S.SCORED}),
    S.SCORED: frozenset({S.AUTO_APPROVED, S.AUTO_REJECTED, S.MANUAL_REVIEW}),
    S.AUTO_APPROVED: frozenset({S.DOCS_VERIFIED, S.DOCS_PENDING, S.REJECTED}),
    S.MANUAL_REVIEW: frozenset({S.DOCS_VERIFIED, S.DOCS_PENDING, S.REJECTED}),
    S.AUTO_REJECTED: frozenset({S.OVERRIDDEN}),
    S.OVERRIDDEN: frozenset({S.DOCS_VERIFIED, S.DOCS_PENDING, S.REJECTED}),
    S.DOCS_PENDING: frozenset({S.AUTO_APPROVED, S.MANUAL_REVIEW, S.OVERRIDDEN, S.REJECTED}),
    S.DOCS_VERIFIED: frozenset({S.APPROVED, S.REJECTED}),
    S.APPROVED: frozenset({S.DISBURSED}),
    S.DISBURSED: frozenset({S.ACTIVE}),
    S.ACTIVE: frozenset({S.CLOSED}),
    S.REJECTED: frozenset(),
    S.CLOSED: frozenset(),
}


def assert_transition(from_state: S, to_state: S) -> None:
    """Raise InvalidStateTransitionError unless from_state -> to_state is allowed."""
    if to_state not in TRANSITIONS[from_state]:
        raise InvalidStateTransitionError(
            f"Cannot move application from {from_state.value} to {to_state.value}"
        )
