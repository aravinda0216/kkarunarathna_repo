"""E11-S3 AC3 (SM-08): a full lifecycle through the API leaves no raw PAN, Aadhaar or document
content in any log output (learned rule 1: scan what is actually emitted, every separator form).

Captured: stdout JSON lines (the real handler), stderr, caplog (root-logger handler that sees the
record *before* redaction), and a recording handler on the root logger and the uvicorn loggers.
"""

import logging
import re
from collections.abc import Iterable, Iterator

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import SignIn
from tests.conftest import LogCapture
from tests.factories.underwriting_api import pdf_file

PAN = "PQRSX6789Z"
AADHAAR = "987654321098"
CONTENT = "PAYSLIP-RAW-XYZ"
APPLICATIONS = "/api/v1/applications"


def variants() -> list[str]:
    """Every rendering of the three secrets that must never appear in output."""
    digits = [AADHAAR[i : i + 4] for i in range(0, 12, 4)]
    return [
        PAN,
        PAN.lower(),
        AADHAAR,
        " ".join(digits),
        "-".join(digits),
        "".join(digits[:2]) + " " + digits[2],
        CONTENT,
        CONTENT.lower(),
        CONTENT.replace("-", "_"),
        CONTENT.replace("-", " "),
    ]


def leaks(texts: Iterable[str], secrets: Iterable[str] | None = None) -> list[str]:
    """Secrets (case-insensitively) found in any text; digit runs with separators included."""
    wanted = list(secrets if secrets is not None else variants())
    haystack = "\n".join(texts).lower()
    squashed = re.sub(r"(?<=\d)[ -](?=\d)", "", haystack)
    return sorted({s for s in wanted if s.lower() in haystack or s.lower() in squashed})


class RecordingHandler(logging.Handler):
    """Keeps every record's message, args and extras as seen before any redaction."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.rendered: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.rendered.append(repr(record.__dict__))
        self.rendered.append(record.getMessage())


@pytest.fixture
def recorder() -> Iterator[RecordingHandler]:
    handler = RecordingHandler()
    names = ["", "uvicorn", "uvicorn.error", "uvicorn.access", "fastapi", "sqlalchemy"]
    loggers = [logging.getLogger(n) for n in names]
    previous = [lg.level for lg in loggers]
    for lg in loggers:
        lg.addHandler(handler)
    logging.getLogger().setLevel(logging.DEBUG)
    yield handler
    for lg, level in zip(loggers, previous, strict=True):
        lg.removeHandler(handler)
        lg.setLevel(level)


def _ok(response: object, expected: int) -> dict[str, object]:
    status = getattr(response, "status_code")  # noqa: B009
    assert status == expected, getattr(response, "text", "")
    body: dict[str, object] = getattr(response, "json")()  # noqa: B009
    return body


def _drive_lifecycle(client: TestClient, sign_in_as: SignIn) -> str:
    """apply, upload, verify, approve, disburse, repay; returns the loan id."""
    applicant, underwriter = sign_in_as("u-applicant-1"), sign_in_as("u-underwriter")
    operations = sign_in_as("u-operations")
    bad = {"product_code": "PERSONAL", "amount": "abc", "pan": PAN, "aadhaar": AADHAAR}
    assert client.post(APPLICATIONS, headers=applicant, json=bad).status_code == 422
    body = {
        "product_code": "PERSONAL",
        "amount": "500000.00",
        "tenure_months": 36,
        "declared_monthly_income": "120000.00",
        "date_of_birth": "1990-03-01",
        "pan": PAN,
        "aadhaar": AADHAAR,
    }
    created = _ok(client.post(APPLICATIONS, headers=applicant, json=body), 201)
    app_id = str(created["id"])
    documents = created["documents"]
    assert isinstance(documents, list)
    assert documents
    content = b"%PDF-1.4\n" + CONTENT.encode() * 40 + b"%%EOF"
    for document in documents:
        base = f"{APPLICATIONS}/{app_id}/documents/{document['id']}"
        files = pdf_file(content=content, filename=f"{CONTENT}.pdf")
        _ok(client.post(f"{base}/upload", headers=applicant, files=files), 200)
        _ok(client.post(f"{base}/verify", headers=underwriter), 200)
    approved = _ok(client.post(f"{APPLICATIONS}/{app_id}/approve", headers=underwriter), 200)
    loan_id = str(approved["loan_id"])
    disburse = {"funding_source": "NEFT-STUB"}
    _ok(client.post(f"/api/v1/loans/{loan_id}/disburse", headers=operations, json=disburse), 201)
    repay = {"amount": "1000.00"}
    _ok(client.post(f"/api/v1/loans/{loan_id}/repayments", headers=operations, json=repay), 201)
    for path in (f"{APPLICATIONS}/{app_id}", f"/api/v1/loans/{loan_id}", "/api/v1/admin/audit-log"):
        client.get(path, headers=sign_in_as("u-admin"))
    return loan_id


def test_full_lifecycle_emits_no_raw_pii_in_any_log(
    client: TestClient,
    sign_in_as: SignIn,
    logs: LogCapture,
    recorder: RecordingHandler,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    caplog.set_level(logging.DEBUG)
    _drive_lifecycle(client, sign_in_as)
    stdout = logs.text()
    assert stdout.strip(), "no JSON log output was captured; the scan would prove nothing"
    assert "correlation_id" in stdout
    assert leaks([stdout]) == [], "structured JSON output"
    assert leaks([caplog.text, *(r.getMessage() for r in caplog.records)]) == [], "caplog"
    assert leaks(recorder.rendered) == [], "raw records before redaction"
    assert leaks([capsys.readouterr().err]) == [], "stderr"


def test_scanner_detects_every_separator_and_case_variant() -> None:
    for secret in variants():
        assert leaks([f"x {secret} y"]) != [], secret
    assert leaks(["XXXXX6789X XXXX XXXX 1098 PAYSLIP-RAW"]) == []


def test_scanner_would_catch_a_leaking_log_call(
    client: TestClient, recorder: RecordingHandler, logs: LogCapture
) -> None:
    logging.getLogger("leaky").info("pan=%s", PAN)
    assert leaks(recorder.rendered) == [PAN, PAN.lower()]
    assert leaks([logs.text()]) == [], "the production handler redacts what the recorder saw"
