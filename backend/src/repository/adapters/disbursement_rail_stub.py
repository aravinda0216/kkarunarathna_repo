"""Offline disbursement rail: no network, deterministic acknowledgements (E8-S2)."""

import hashlib

from src.types.enums import FundingSource
from src.types.errors import ValidationError
from src.types.money import Money

_REFERENCE_DIGITS = 1_000_000


class DisbursementRailStub:
    """Satisfies `DisbursementRailPort`. Nothing is transmitted anywhere."""

    def send(self, loan_id: str, amount: Money, funding_source: str) -> str:
        """Acknowledge a release as `<funding_source>-<6 digits>`; the same call, the same ack."""
        try:
            source = FundingSource(funding_source)
        except ValueError as error:
            raise ValidationError("Unsupported funding source") from error
        digest = hashlib.sha256(f"{loan_id}|{amount}|{source.value}".encode()).digest()
        number = int.from_bytes(digest[:4], "big") % _REFERENCE_DIGITS
        return f"{source.value}-{number:06d}"
