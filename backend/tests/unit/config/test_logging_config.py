import json
import logging
from collections.abc import Iterator

import pytest

from src.config.context import correlation_id_var
from src.config.logging_config import JsonFormatter, PiiRedactionFilter, configure_logging
from src.config.settings import Settings


class _Applicant:
    def __str__(self) -> str:
        return "Applicant(ABCDE1234F)"


@pytest.fixture
def root_restored() -> Iterator[logging.Logger]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield root
    root.handlers[:] = handlers
    root.setLevel(level)


def _lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, object]]:
    out = capsys.readouterr().out
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def test_record_is_single_line_json_with_required_keys(
    root_restored: logging.Logger, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(Settings(log_level="INFO"))
    log = logging.getLogger("truelend.test")
    token = correlation_id_var.set("abc-123")
    try:
        log.info("hello\nworld", extra={"application_id": "APP-1"})
        try:
            raise ValueError("boom ABCDE1234F")
        except ValueError:
            log.exception("failed")
    finally:
        correlation_id_var.reset(token)
    log.info("unbound")
    recs = _lines(capsys)
    assert len(recs) == 3
    first = recs[0]
    assert {"timestamp", "level", "logger", "message", "correlation_id"} <= first.keys()
    assert first["message"] == "hello\nworld"
    assert first["level"] == "INFO"
    assert first["logger"] == "truelend.test"
    assert first["correlation_id"] == "abc-123"
    assert first["application_id"] == "APP-1"
    assert "ValueError" in str(recs[1]["exception"])
    assert "ABCDE1234F" not in str(recs[1]["exception"])
    assert recs[2]["correlation_id"] is None


def test_pii_is_redacted_for_any_logger(
    root_restored: logging.Logger, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(Settings(log_level="INFO"))
    child = logging.getLogger("truelend.a.b")
    child.info("PAN ABCDE1234F aadhaar 123456789012 amount 150000.00")
    child.info("pan %s aadhaar %s", "ABCDE1234F", "1234 5678 9012")
    logging.getLogger().info("root ABCDE1234F")
    child.info("x", extra={"pan": "ABCDE1234F", "file_content": "secret", "n": "ref ABCDE1234F"})
    raw = capsys.readouterr().out
    for secret in ("ABCDE1234F", "123456789012", "1234 5678 9012", "secret"):
        assert secret not in raw
    assert "150000.00" in raw
    last = json.loads(raw.splitlines()[-1])
    assert "pan" not in last
    assert "file_content" not in last
    assert last["n"] == "ref XXXXX1234X"


def test_configure_logging_is_idempotent_and_honours_level(
    root_restored: logging.Logger, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(Settings(log_level="WARNING"))
    configure_logging(Settings(log_level="WARNING"))
    logging.getLogger("t").info("quiet")
    logging.getLogger("t").warning("loud")
    recs = _lines(capsys)
    assert [r["message"] for r in recs] == ["loud"]


def test_configure_logging_defaults_to_environment_settings(
    root_restored: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    configure_logging()
    assert logging.getLogger().level == logging.ERROR


def test_filter_and_formatter_directly() -> None:
    rec = logging.LogRecord("n", logging.INFO, "p", 1, "id %s", ("ABCDE1234F",), None)
    assert PiiRedactionFilter().filter(rec) is True
    assert json.loads(JsonFormatter().format(rec))["message"] == "id XXXXX1234X"


@pytest.mark.parametrize(
    "extra",
    [
        {"ids": {"ABCDE1234F"}},
        {"ids": frozenset({"ABCDE1234F"})},
        {"blob": b"ABCDE1234F"},
        {"applicant": _Applicant()},
        {"ref": 123456789012},
        {"m": {"ABCDE1234F": 1}},
        {"m": {123456789012: 1}},
    ],
)
def test_non_string_extras_do_not_leak_pii(
    root_restored: logging.Logger, capsys: pytest.CaptureFixture[str], extra: dict[str, object]
) -> None:
    configure_logging(Settings(log_level="INFO"))
    logging.getLogger("t").info("x", extra=extra)
    raw = capsys.readouterr().out
    assert "ABCDE1234F" not in raw
    assert "123456789012" not in raw
    json.loads(raw)


def test_formatter_redacts_without_filter_and_keeps_json_valid() -> None:
    rec = logging.LogRecord("n", logging.INFO, "p", 1, "m", None, None)
    rec.__dict__.update(
        {"ref": 123456789012, "o": _Applicant(), "amount": 150000.5, "n": 42, "pan": "x"}
    )
    token = correlation_id_var.set("abc-123")
    try:
        data = json.loads(JsonFormatter().format(rec))
    finally:
        correlation_id_var.reset(token)
    assert data["ref"] == "XXXX XXXX 9012"
    assert data["o"] == "Applicant(XXXXX1234X)"
    assert data["amount"] == 150000.5
    assert data["n"] == 42
    assert data["correlation_id"] == "abc-123"
    assert "pan" not in data
    assert {"timestamp", "level", "logger", "message"} <= data.keys()


def test_float_decimal_and_cyclic_extras_are_masked_through_handler(
    root_restored: logging.Logger, capsys: pytest.CaptureFixture[str]
) -> None:
    from decimal import Decimal

    configure_logging(Settings(log_level="INFO"))
    log = logging.getLogger("truelend.float")
    cyc: dict[str, object] = {"n": 1}
    cyc["me"] = cyc
    cyc_list: list[object] = []
    cyc_list.append(cyc_list)
    log.info("a", extra={"f": 123456789012.0})
    log.info("b", extra={"applicant": {"aadhaar_num": 987654321098.0}})
    log.info("c", extra={"d": Decimal("123456789012")})
    log.info("d", extra={"cyc": cyc, "cl": cyc_list})
    log.info("e", extra={"rate": 13.5, "n": 120})
    out = capsys.readouterr().out
    lines = [json.loads(line) for line in out.splitlines() if line.strip()]
    assert len(lines) == 5
    for secret in ("123456789012", "987654321098"):
        assert secret not in out
    assert lines[3]["cyc"] == {"n": 1, "me": "<recursive>"}
    assert lines[3]["cl"] == ["<recursive>"]
    assert lines[4]["rate"] == 13.5
    assert lines[4]["n"] == 120
