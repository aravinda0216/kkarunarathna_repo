"""E8-S2: the offline rail stub acknowledges releases deterministically."""

import hashlib

import pytest

from src.repository.adapters.disbursement_rail_stub import DisbursementRailStub
from src.types.errors import ValidationError
from src.types.money import Money
from src.types.ports import DisbursementRailPort


def expected_ack(loan_id: str, amount: str, funding_source: str) -> str:
    digest = hashlib.sha256(f"{loan_id}|{amount}|{funding_source}".encode()).digest()
    return f"{funding_source}-{int.from_bytes(digest[:4], 'big') % 1000000:06d}"


def test_stub_satisfies_the_rail_port() -> None:
    assert isinstance(DisbursementRailStub(), DisbursementRailPort)


@pytest.mark.parametrize("funding_source", ["NEFT-STUB", "RTGS-STUB", "IMPS-STUB"])
def test_ack_is_deterministic_and_formatted(funding_source: str) -> None:
    rail = DisbursementRailStub()
    ack = rail.send("LN-000001", Money("100000.00"), funding_source)
    assert ack == expected_ack("LN-000001", "100000.00", funding_source)
    assert ack.startswith(f"{funding_source}-")
    assert len(ack.rsplit("-", 1)[1]) == 6
    assert rail.send("LN-000001", Money("100000.00"), funding_source) == ack


def test_ack_depends_on_loan_amount_and_source() -> None:
    rail = DisbursementRailStub()
    acks = {
        rail.send("LN-000001", Money("100000.00"), "NEFT-STUB"),
        rail.send("LN-000002", Money("100000.00"), "NEFT-STUB"),
        rail.send("LN-000001", Money("100000.01"), "NEFT-STUB"),
        rail.send("LN-000001", Money("100000.00"), "RTGS-STUB"),
        rail.send("LN-000001", Money("100000.00"), "IMPS-STUB"),
    }
    assert len(acks) == 5


def test_ack_digits_cover_the_whole_six_digit_range() -> None:
    rail = DisbursementRailStub()
    numbers = [
        int(rail.send(f"LN-{i:06d}", Money("1.00"), "NEFT-STUB").rsplit("-", 1)[1])
        for i in range(2000)
    ]
    assert max(numbers) > 900000
    assert min(numbers) < 100000
    assert max(numbers) < 1000000


@pytest.mark.parametrize("funding_source", ["SWIFT", "", "neft-stub", "NEFT-STUB "])
def test_unknown_funding_sources_are_refused(funding_source: str) -> None:
    with pytest.raises(ValidationError):
        DisbursementRailStub().send("LN-000001", Money("100000.00"), funding_source)
