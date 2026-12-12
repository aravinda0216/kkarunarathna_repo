import itertools

import pytest

from src.types.enums import ApplicationState as S
from src.types.errors import InvalidStateTransitionError
from src.types.state_machine import TRANSITIONS, assert_transition

ALLOWED_PAIRS = {
    (S.SUBMITTED, S.SCORED),
    (S.SCORED, S.AUTO_APPROVED),
    (S.SCORED, S.AUTO_REJECTED),
    (S.SCORED, S.MANUAL_REVIEW),
    (S.AUTO_APPROVED, S.DOCS_VERIFIED),
    (S.AUTO_APPROVED, S.DOCS_PENDING),
    (S.AUTO_APPROVED, S.REJECTED),
    (S.MANUAL_REVIEW, S.DOCS_VERIFIED),
    (S.MANUAL_REVIEW, S.DOCS_PENDING),
    (S.MANUAL_REVIEW, S.REJECTED),
    (S.AUTO_REJECTED, S.OVERRIDDEN),
    (S.OVERRIDDEN, S.DOCS_VERIFIED),
    (S.OVERRIDDEN, S.DOCS_PENDING),
    (S.OVERRIDDEN, S.REJECTED),
    (S.DOCS_PENDING, S.AUTO_APPROVED),
    (S.DOCS_PENDING, S.MANUAL_REVIEW),
    (S.DOCS_PENDING, S.OVERRIDDEN),
    (S.DOCS_PENDING, S.REJECTED),
    (S.DOCS_VERIFIED, S.APPROVED),
    (S.DOCS_VERIFIED, S.REJECTED),
    (S.APPROVED, S.DISBURSED),
    (S.DISBURSED, S.ACTIVE),
    (S.ACTIVE, S.CLOSED),
}


def test_documented_transitions_do_not_raise() -> None:
    assert_transition(S.SCORED, S.AUTO_APPROVED)
    assert_transition(S.AUTO_REJECTED, S.OVERRIDDEN)


def test_submitted_to_disbursed_raises() -> None:
    with pytest.raises(InvalidStateTransitionError) as exc:
        assert_transition(S.SUBMITTED, S.DISBURSED)
    assert exc.value.code == "INVALID_STATE"
    assert "SUBMITTED" in str(exc.value)


def test_table_covers_every_state_and_terminals_are_empty() -> None:
    assert set(TRANSITIONS) == set(S)
    assert TRANSITIONS[S.REJECTED] == frozenset()
    assert TRANSITIONS[S.CLOSED] == frozenset()


@pytest.mark.parametrize(("src", "dst"), list(itertools.product(S, S)))
def test_all_ordered_pairs(src: S, dst: S) -> None:
    if (src, dst) in ALLOWED_PAIRS:
        assert_transition(src, dst)
    else:
        with pytest.raises(InvalidStateTransitionError):
            assert_transition(src, dst)


def test_pair_count_matches_table() -> None:
    assert sum(len(v) for v in TRANSITIONS.values()) == len(ALLOWED_PAIRS)
