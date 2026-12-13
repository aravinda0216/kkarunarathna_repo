"""E5-S2 AC1 / F097, F098: bureau flags are a pure function of sha256(PAN)."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.repository.adapters.bureau_stub import BureauStub
from src.types.ports import BureauPort

FLAGS = ("prior_default", "recent_delinquency", "high_existing_emi")
BACKEND = Path(__file__).resolve().parents[3]


def oracle(pan: str) -> tuple[bool, bool, bool]:
    """Independent recomputation: byte 0 < 26, byte 1 < 38, byte 2 < 64."""
    digest = hashlib.sha256(pan.strip().upper().encode("ascii")).digest()
    return (digest[0] < 26, digest[1] < 38, digest[2] < 64)


def flags_of(stub: BureauStub, pan: str) -> tuple[bool, bool, bool]:
    result = stub.lookup(pan)
    return (result.prior_default, result.recent_delinquency, result.high_existing_emi)


def test_lookup_is_identical_across_50_calls() -> None:
    stub = BureauStub()
    results = {flags_of(stub, "ABCDE1234F") for _ in range(50)}
    assert results == {(False, False, False)}


@pytest.mark.parametrize(
    ("pan", "expected"),
    [
        ("TRLPA0001K", oracle("TRLPA0001K")),
        ("TRLPA0021K", oracle("TRLPA0021K")),
        ("TRLPA0004K", oracle("TRLPA0004K")),
    ],
)
def test_lookup_matches_the_sha256_oracle(pan: str, expected: tuple[bool, bool, bool]) -> None:
    assert flags_of(BureauStub(), pan) == expected


@pytest.mark.parametrize("variant", ["abcde1234f", " ABCDE1234F ", "AbCdE1234f\n"])
def test_pan_is_normalised_before_hashing(variant: str) -> None:
    assert flags_of(BureauStub(), variant) == oracle("ABCDE1234F")


def test_3000_synthetic_pans_match_the_oracle_and_the_distribution() -> None:
    stub = BureauStub()
    counts = [0, 0, 0]
    combinations = set()
    for i in range(3000):
        pan = f"TRLPA{i:04d}K"
        got = flags_of(stub, pan)
        assert got == oracle(pan), pan
        combinations.add(got)
        for index, flag in enumerate(got):
            counts[index] += flag
    assert counts == [298, 424, 740]
    assert len(combinations) == 8


def test_flags_are_real_booleans() -> None:
    result = BureauStub().lookup("TRLPA0001K")
    assert all(type(getattr(result, name)) is bool for name in FLAGS)


def _pans_at_the_thresholds() -> dict[tuple[int, int], str]:
    wanted = {(0, 25), (0, 26), (1, 37), (1, 38), (2, 63), (2, 64)}
    found: dict[tuple[int, int], str] = {}
    for i in range(60000):
        pan = f"TRLPB{i % 10000:04d}{chr(65 + i // 10000)}"
        digest = hashlib.sha256(pan.encode()).digest()
        for index, value in wanted:
            if digest[index] == value:
                found.setdefault((index, value), pan)
        if len(found) == len(wanted):
            break
    assert len(found) == len(wanted)
    return found


@pytest.mark.parametrize(
    ("index", "value", "flagged"),
    [(0, 25, True), (0, 26, False), (1, 37, True), (1, 38, False), (2, 63, True), (2, 64, False)],
)
def test_thresholds_are_strict_less_than(index: int, value: int, flagged: bool) -> None:
    pan = _pans_at_the_thresholds()[(index, value)]
    assert flags_of(BureauStub(), pan)[index] is flagged


def test_each_flag_depends_on_its_own_digest_byte_only() -> None:
    stub = BureauStub()
    for i in range(400):
        pan = f"TRLPC{i:04d}K"
        digest = hashlib.sha256(pan.encode()).digest()
        got = flags_of(stub, pan)
        assert got[0] == (digest[0] < 26)
        assert got[1] == (digest[1] < 38)
        assert got[2] == (digest[2] < 64)


def test_flags_are_identical_across_processes_with_different_hash_seeds() -> None:
    pans = ["ABCDE1234F", "TRLPA0001K", "TRLPA0021K", "TRLPB0007Z"]
    code = (
        "import json,sys\n"
        "from src.repository.adapters.bureau_stub import BureauStub\n"
        "stub = BureauStub()\n"
        "print(json.dumps({p: [getattr(stub.lookup(p), f) for f in "
        "('prior_default','recent_delinquency','high_existing_emi')] "
        "for p in json.loads(sys.argv[1])}, sort_keys=True))\n"
    )
    outputs = set()
    for seed in ("0", "1", "random"):
        completed = subprocess.run(
            [sys.executable, "-c", code, json.dumps(pans)],
            capture_output=True,
            text=True,
            cwd=BACKEND,
            env={**os.environ, "PYTHONHASHSEED": seed},
            check=True,
        )
        outputs.add(completed.stdout.strip())
    assert len(outputs) == 1
    assert json.loads(outputs.pop()) == {p: list(oracle(p)) for p in pans}


def test_stub_satisfies_the_bureau_port_and_reports_flags_only() -> None:
    stub = BureauStub()
    assert isinstance(stub, BureauPort)
    report = stub.fetch_report("ABCDE1234F")
    assert report == {
        "prior_default": False,
        "recent_delinquency": False,
        "high_existing_emi": False,
    }
    assert stub.fetch_report("TRLPA0021K") == dict(zip(FLAGS, oracle("TRLPA0021K"), strict=True))


def test_no_pan_in_repr_or_str() -> None:
    stub = BureauStub()
    for obj in (stub, stub.lookup("ABCDE1234F"), stub.fetch_report("ABCDE1234F")):
        assert "ABCDE1234F" not in repr(obj)
        assert "ABCDE1234F" not in str(obj)
