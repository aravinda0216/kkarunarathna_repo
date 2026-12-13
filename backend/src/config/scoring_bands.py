"""Score formula tables (data-models.md 5.2): the one place band and penalty numbers live.

score = clamp(300, 900, BASE_SCORE + income_points + age_points - penalties)
"""

from decimal import Decimal
from typing import NamedTuple


class IncomeBand(NamedTuple):
    """Declared monthly income band; `lower` is inclusive and None for the lowest band."""

    lower: Decimal | None
    points: int
    label: str


class AgeBand(NamedTuple):
    """Completed-years band; `lower` is inclusive and None for the lowest band."""

    lower: int | None
    points: int
    label: str


BASE_SCORE = 600

INCOME_BANDS: tuple[IncomeBand, ...] = (
    IncomeBand(None, -40, "0-19999.99"),
    IncomeBand(Decimal("20000"), 0, "20000-34999.99"),
    IncomeBand(Decimal("35000"), 50, "35000-59999.99"),
    IncomeBand(Decimal("60000"), 100, "60000-99999.99"),
    IncomeBand(Decimal("100000"), 150, "100000-199999.99"),
    IncomeBand(Decimal("200000"), 180, "200000+"),
)

AGE_BANDS: tuple[AgeBand, ...] = (
    AgeBand(None, -20, "<=20"),
    AgeBand(21, 0, "21-25"),
    AgeBand(26, 40, "26-35"),
    AgeBand(36, 60, "36-50"),
    AgeBand(51, 30, "51-60"),
    AgeBand(61, 0, "61+"),
)

FLAG_PENALTIES: dict[str, int] = {
    "prior_default": 200,
    "recent_delinquency": 120,
    "high_existing_emi": 60,
}
