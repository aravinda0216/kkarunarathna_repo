"""Deterministic credit-bureau stub: flags come from the SHA-256 of the PAN (E5-S2 AC1).

Python's salted `hash()` is never used, so the same PAN gives the same flags in every
process. The PAN is hashed and discarded; it is never stored, logged or returned.
"""

import hashlib

from src.types.underwriting import BureauFlags

# A flag is set when its digest byte is below the threshold: ~10%, ~15% and ~25% of PANs.
_PRIOR_DEFAULT_BELOW = 26
_RECENT_DELINQUENCY_BELOW = 38
_HIGH_EXISTING_EMI_BELOW = 64


class BureauStub:
    """Satisfies `BureauPort`."""

    def lookup(self, pan: str) -> BureauFlags:
        digest = hashlib.sha256(pan.strip().upper().encode("utf-8")).digest()
        return BureauFlags(
            prior_default=digest[0] < _PRIOR_DEFAULT_BELOW,
            recent_delinquency=digest[1] < _RECENT_DELINQUENCY_BELOW,
            high_existing_emi=digest[2] < _HIGH_EXISTING_EMI_BELOW,
        )

    def fetch_report(self, pan: str) -> dict[str, object]:
        """The bureau report as the three flags only; it never repeats the PAN."""
        return dict(self.lookup(pan).model_dump())
