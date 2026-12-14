"""Deterministic credit score from age, income and bureau flags (E5-S2 AC2-AC5)."""

from decimal import Decimal
from typing import Any

from src.config import scoring_bands as bands
from src.types.underwriting import BureauFlags, ScoreResult


def _select[B: (bands.IncomeBand, bands.AgeBand)](table: tuple[B, ...], value: Decimal | int) -> B:
    """The band with the highest inclusive lower bound not above `value`."""
    chosen = table[0]
    for band in table[1:]:
        if band.lower is not None and value >= band.lower:
            chosen = band
    return chosen


class ScoringService:
    """Pure arithmetic over `config/scoring_bands.py`; no clock, randomness or I/O."""

    def score(self, age: int, monthly_income: Decimal, flags: BureauFlags) -> ScoreResult:
        income_band = _select(bands.INCOME_BANDS, monthly_income)
        age_band = _select(bands.AGE_BANDS, age)
        penalties = sum(
            points for flag, points in bands.FLAG_PENALTIES.items() if getattr(flags, flag)
        )
        raw = bands.BASE_SCORE + income_band.points + age_band.points - penalties
        inputs: dict[str, Any] = {
            "age": age,
            "age_band": age_band.label,
            "income_band": income_band.label,
            "flags": {flag: bool(getattr(flags, flag)) for flag in bands.FLAG_PENALTIES},
            "points": {
                "base": bands.BASE_SCORE,
                "income": income_band.points,
                "age": age_band.points,
                "penalties": penalties,
            },
        }
        return ScoreResult(score=max(300, min(900, raw)), inputs=inputs)
