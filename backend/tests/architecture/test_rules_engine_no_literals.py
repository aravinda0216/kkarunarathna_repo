"""E5-S3 AC5 / F109: the domain rule modules contain no literal product codes (even in comments)."""

import re
from pathlib import Path

DOMAIN = Path(__file__).parents[2] / "src" / "domain"
SOURCES = (DOMAIN / "eligibility_rules.py", DOMAIN / "underwriting_rules.py")
PRODUCT_CODES = ("PERSONAL", "VEHICLE", "EDUCATION")


def product_code_hits(text: str) -> list[tuple[int, str]]:
    pattern = re.compile("|".join(PRODUCT_CODES), re.IGNORECASE)
    return [
        (number, match.group(0))
        for number, line in enumerate(text.splitlines(), start=1)
        for match in pattern.finditer(line)
    ]


def test_rule_modules_have_no_product_code_literals() -> None:
    for source in SOURCES:
        assert product_code_hits(source.read_text(encoding="utf-8")) == [], source.name


def test_scanner_detects_string_and_comment_occurrences() -> None:
    assert product_code_hits('x = "VEHICLE"') == [(1, "VEHICLE")]
    assert product_code_hits("# personal special case") == [(1, "personal")]
    assert product_code_hits("clean = 1") == []
