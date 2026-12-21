"""E5-S2 AC2-AC5 / F099-F102: the score formula, clamp, determinism and inputs snapshot."""

import itertools
import json
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from src.config import scoring_bands
from src.service.scoring_service import ScoringService
from src.types.underwriting import BureauFlags

BACKEND = Path(__file__).resolve().parents[3]
INCOME_BANDS = [
    (Decimal("0"), -40, "0-19999.99"),
    (Decimal("20000"), 0, "20000-34999.99"),
    (Decimal("35000"), 50, "35000-59999.99"),
    (Decimal("60000"), 100, "60000-99999.99"),
    (Decimal("100000"), 150, "100000-199999.99"),
    (Decimal("200000"), 180, "200000+"),
]
AGE_BANDS = [
    (-(10**9), -20, "<=20"),
    (21, 0, "21-25"),
    (26, 40, "26-35"),
    (36, 60, "36-50"),
    (51, 30, "51-60"),
    (61, 0, "61+"),
]
PENALTIES = {"prior_default": 200, "recent_delinquency": 120, "high_existing_emi": 60}
INCOMES = [
    Decimal(x)
    for x in (
        "0",
        "19999.99",
        "20000",
        "34999.99",
        "35000",
        "59999.99",
        "60000",
        "99999.99",
        "100000",
        "199999.99",
        "200000",
        "500000",
    )
]


def flags(prior: bool = False, recent: bool = False, emi: bool = False) -> BureauFlags:
    return BureauFlags(prior_default=prior, recent_delinquency=recent, high_existing_emi=emi)


def oracle(age: int, income: Decimal, combo: tuple[bool, bool, bool]) -> tuple[int, int, int]:
    penalties = sum(p for p, flag in zip(PENALTIES.values(), combo, strict=True) if flag)
    income_points = [b for b in INCOME_BANDS if income >= b[0]][-1][1]
    age_points = [b for b in AGE_BANDS if age >= b[0]][-1][1]
    raw = 600 + income_points + age_points - penalties
    return max(300, min(900, raw)), income_points, penalties


@pytest.fixture
def scorer() -> ScoringService:
    return ScoringService()


def test_grid_of_5088_cases_equals_the_formula(scorer: ScoringService) -> None:
    clamped = 0
    seen = set()
    count = 0
    for age in range(18, 71):
        for income in INCOMES:
            for combo in itertools.product((False, True), repeat=3):
                result = scorer.score(age, income, flags(*combo))
                assert type(result.score) is int
                expected = oracle(age, income, (combo[0], combo[1], combo[2]))[0]
                assert result.score == expected, (age, income, combo)
                clamped += result.score == 300
                seen.add(result.score)
                count += 1
    assert (count, clamped, len(seen), min(seen), max(seen)) == (5088, 452, 52, 300, 840)


@pytest.mark.parametrize(
    ("age", "income", "combo", "expected"),
    [
        (40, "120000.00", (False, False, False), 810),
        (40, "250000.00", (False, False, False), 840),
        (18, "0", (True, True, True), 300),
        (18, "0.00", (False, False, False), 540),
        (30, "60000.00", (False, False, False), 740),
        (30, "60000.00", (True, False, True), 480),
    ],
)
def test_worked_examples(
    scorer: ScoringService, age: int, income: str, combo: tuple[bool, bool, bool], expected: int
) -> None:
    assert scorer.score(age, Decimal(income), flags(*combo)).score == expected


def test_score_is_deterministic_over_100_calls(scorer: ScoringService) -> None:
    results = {scorer.score(30, Decimal("60000.00"), flags()).score for _ in range(100)}
    assert results == {740}
    snapshots = {
        json.dumps(scorer.score(30, Decimal("60000.00"), flags(True, False, True)).inputs)
        for _ in range(100)
    }
    assert len(snapshots) == 1


def test_score_is_identical_in_other_processes() -> None:
    code = (
        "from decimal import Decimal\n"
        "from src.service.scoring_service import ScoringService\n"
        "from src.types.underwriting import BureauFlags\n"
        "flags = BureauFlags(\n"
        "    prior_default=True, recent_delinquency=False, high_existing_emi=True\n"
        ")\n"
        "print(ScoringService().score(30, Decimal('60000.00'), flags).score)\n"
    )
    outputs = set()
    for seed in ("0", "random"):
        completed = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            cwd=BACKEND,
            env={**os.environ, "PYTHONHASHSEED": seed},
            check=True,
        )
        outputs.add(completed.stdout.strip())
    assert outputs == {"480"}


def test_literal_f101_example(scorer: ScoringService) -> None:
    base = scorer.score(30, Decimal("60000.00"), flags()).score
    assert base == 740
    assert scorer.score(30, Decimal("60000.00"), flags(prior=True)).score == 540
    assert scorer.score(30, Decimal("60000.00"), flags(recent=True)).score == 620
    assert scorer.score(30, Decimal("60000.00"), flags(emi=True)).score == 680


def test_each_adverse_flag_strictly_lowers_the_score_unless_clamped(
    scorer: ScoringService,
) -> None:
    strict = bound = 0
    for age in range(18, 71):
        for income in (
            Decimal(x)
            for x in ("0", "19999.99", "20000", "35000", "60000", "100000", "200000", "500000")
        ):
            for others in itertools.product((False, True), repeat=2):
                for which in range(3):
                    off = list(others)
                    off.insert(which, False)
                    on = list(others)
                    on.insert(which, True)
                    lower = scorer.score(age, income, flags(*on)).score
                    higher = scorer.score(age, income, flags(*off)).score
                    if higher > 300:
                        assert lower < higher
                        strict += 1
                    else:
                        assert lower == higher == 300
                        bound += 1
    assert strict + bound == 5088
    assert strict > 0
    assert bound > 0


def test_penalties_are_additive(scorer: ScoringService) -> None:
    base = scorer.score(40, Decimal("120000.00"), flags()).score
    expected = {(1, 0, 0): 200, (0, 1, 0): 120, (0, 0, 1): 60, (1, 1, 0): 320, (1, 1, 1): 380}
    for combo, penalty in expected.items():
        got = scorer.score(40, Decimal("120000.00"), flags(*(bool(x) for x in combo))).score
        assert got == base - penalty


def test_inputs_snapshot_worked_example(scorer: ScoringService) -> None:
    result = scorer.score(40, Decimal("120000.00"), flags())
    assert result.inputs == {
        "age": 40,
        "age_band": "36-50",
        "income_band": "100000-199999.99",
        "flags": {"prior_default": False, "recent_delinquency": False, "high_existing_emi": False},
        "points": {"base": 600, "income": 150, "age": 60, "penalties": 0},
    }
    assert result.score == 810


def test_inputs_snapshot_labels_and_points_at_every_boundary(scorer: ScoringService) -> None:
    for age in (18, 20, 21, 25, 26, 35, 36, 50, 51, 60, 61, 70):
        for income in INCOMES:
            for combo in ((False, False, False), (True, False, False), (True, True, True)):
                result = scorer.score(age, income, flags(*combo))
                score, income_points, penalties = oracle(age, income, combo)
                income_band = [b for b in INCOME_BANDS if income >= b[0]][-1]
                age_band = [b for b in AGE_BANDS if age >= b[0]][-1]
                assert result.inputs == {
                    "age": age,
                    "age_band": age_band[2],
                    "income_band": income_band[2],
                    "flags": dict(zip(PENALTIES, combo, strict=True)),
                    "points": {
                        "base": 600,
                        "income": income_points,
                        "age": age_band[1],
                        "penalties": penalties,
                    },
                }
                assert result.score == score


def test_inputs_carry_no_pan_aadhaar_or_income(scorer: ScoringService) -> None:
    result = scorer.score(40, Decimal("123456.78"), flags())
    assert set(result.inputs) == {"age", "age_band", "income_band", "flags", "points"}
    assert "123456" not in json.dumps(result.inputs)
    json.dumps(result.inputs, allow_nan=False)
    assert "123456.78" not in repr(result)


def test_score_is_clamped_at_both_ends(
    scorer: ScoringService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(scoring_bands, "BASE_SCORE", 5000)
    assert scorer.score(40, Decimal("120000.00"), flags()).score == 900
    monkeypatch.setattr(scoring_bands, "BASE_SCORE", -5000)
    assert scorer.score(40, Decimal("120000.00"), flags()).score == 300


def test_band_tables_are_the_documented_ones() -> None:
    assert scoring_bands.BASE_SCORE == 600
    assert [(b.lower, b.points, b.label) for b in scoring_bands.INCOME_BANDS][1:] == [
        (b[0], b[1], b[2]) for b in INCOME_BANDS[1:]
    ]
    assert scoring_bands.INCOME_BANDS[0][1:] == (-40, "0-19999.99")
    assert [(b.lower, b.points, b.label) for b in scoring_bands.AGE_BANDS][1:] == [
        (b[0], b[1], b[2]) for b in AGE_BANDS[1:]
    ]
    assert scoring_bands.AGE_BANDS[0][1:] == (-20, "<=20")
    assert scoring_bands.FLAG_PENALTIES == PENALTIES


def test_service_holds_no_band_literals() -> None:
    import ast

    source = (BACKEND / "src/service/scoring_service.py").read_text()
    numbers = {
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, int | float)
        and not isinstance(node.value, bool)
    }
    assert numbers <= {0, 1, 300, 900}
