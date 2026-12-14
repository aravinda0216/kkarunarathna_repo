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


def _strict_loads(line: str) -> dict[str, object]:
    def _reject(name: str) -> object:
        raise AssertionError(f"non-standard JSON constant {name}")

    parsed = json.loads(line, parse_constant=_reject)
    assert isinstance(parsed, dict)
    return parsed


class _BadStr:
    def __str__(self) -> str:
        raise RuntimeError("no str")


class _BadKey(_BadStr):
    def __hash__(self) -> int:
        return 1

    def __eq__(self, other: object) -> bool:
        return self is other


def test_hardened_inputs_never_drop_or_break_records(
    root_restored: logging.Logger, capsys: pytest.CaptureFixture[str]
) -> None:
    from decimal import Decimal

    configure_logging(Settings(log_level="INFO"))
    log = logging.getLogger("truelend.hard")
    deep: list[object] = []
    for _ in range(3000):
        deep = [deep]
    cases: list[dict[str, object]] = [
        {"v": float("nan")},
        {"v": [float("inf"), float("-inf")]},
        {"v": Decimal("NaN"), "w": Decimal("-Infinity")},
        {"m": {float("nan"): 1}},
        {"m": {Decimal("1.5"): 1, (1, 2): 2, object(): 3}},
        {"m": {_BadKey(): _BadStr()}},
        {"v": _BadStr()},
        {"m": {"a": {1234567890123: [1234 - 1]}}},
        {"deep": deep},
        {"a": "1234-5678-9012", "b": "1234 5678 9012", "c": "abcde1234f", "d": "AbCdE1234F"},
        {"m": {"abcde1234f": 1, "1234-5678-9012": 2}},
    ]
    for i, extra in enumerate(cases):
        log.info("case %d", i, extra=extra)
    log.info("pct %s %s", "abcde1234f", "1234-5678-9012")
    captured = capsys.readouterr()
    assert "Logging error" not in captured.err
    lines = [line for line in captured.out.splitlines() if line.strip()]
    assert len(lines) == len(cases) + 1
    recs = [_strict_loads(line) for line in lines]
    assert recs[0]["v"] == "NaN"
    assert recs[1]["v"] == ["Infinity", "-Infinity"]
    assert recs[2]["v"] == "NaN"
    assert recs[2]["w"] == "-Infinity"
    assert recs[3]["m"] == {"NaN": 1}
    assert "1.5" in recs[4]["m"]  # type: ignore[operator]
    assert recs[5]["m"] == {"<unprintable>": "<unprintable>"}
    assert recs[6]["v"] == "<unprintable>"
    assert recs[10]["m"] == {"XXXXX1234X": 1, "XXXX XXXX 9012": 2}
    assert recs[-1]["message"] == "pct XXXXX1234X XXXX XXXX 9012"
    for secret in ("abcde1234f", "AbCdE1234F", "1234-5678-9012", "1234 5678 9012"):
        assert secret not in captured.out


def test_unformattable_message_arg_does_not_raise() -> None:
    rec = logging.LogRecord("n", logging.INFO, "p", 1, "arg %s", (_BadStr(),), None)
    assert PiiRedactionFilter().filter(rec) is True
    assert _strict_loads(JsonFormatter().format(rec))["message"] == "arg %s"
    bare = logging.LogRecord("n", logging.INFO, "p", 1, "arg %s", (_BadStr(),), None)
    assert _strict_loads(JsonFormatter().format(bare))["message"] == "arg %s"


def test_clean_unknown_object_is_stringified_via_default() -> None:
    from datetime import date

    rec = logging.LogRecord("n", logging.INFO, "p", 1, "m", None, None)
    rec.__dict__["d"] = date(2027, 1, 31)
    assert _strict_loads(JsonFormatter().format(rec))["d"] == "2027-01-31"


def test_formatter_fallback_when_rendering_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    import src.config.logging_config as lc

    def boom(_value: object) -> object:
        raise RuntimeError("boom")

    monkeypatch.setattr(lc, "mask_pii", boom)
    rec = logging.LogRecord("n", logging.INFO, "p", 1, "id ABCDE1234F", None, None)
    data = _strict_loads(JsonFormatter().format(rec))
    assert data["message"] == "id XXXXX1234X"
    assert data["error"] == "log_render_failed"
