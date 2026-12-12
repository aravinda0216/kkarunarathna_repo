import json
from decimal import Decimal

import pytest

from src.config.masking import mask_aadhaar, mask_pan, mask_pii, redact_text


def test_mask_pan() -> None:
    assert mask_pan("ABCDE1234F") == "XXXXX1234X"


def test_mask_aadhaar_plain_and_grouped() -> None:
    assert mask_aadhaar("123456789012") == "XXXX XXXX 9012"
    assert mask_aadhaar("1234 5678 9012") == "XXXX XXXX 9012"


@pytest.mark.parametrize("bad", ["abcde1234f", "ABCDE12345", ""])
def test_mask_pan_rejects_invalid(bad: str) -> None:
    with pytest.raises(ValueError, match="valid"):
        mask_pan(bad)


@pytest.mark.parametrize("bad", ["12345", "12345678901a", "1234567890123"])
def test_mask_aadhaar_rejects_invalid(bad: str) -> None:
    with pytest.raises(ValueError, match="valid"):
        mask_aadhaar(bad)


def test_redact_text() -> None:
    out = redact_text("PAN ABCDE1234F aadhaar 123456789012 / 1234 5678 9012 amount 150000.00")
    assert "ABCDE1234F" not in out
    assert "123456789012" not in out
    assert "1234 5678 9012" not in out
    assert "XXXXX1234X" in out
    assert "XXXX XXXX 9012" in out
    assert "150000.00" in out


def test_mask_pii_recurses_and_drops_keys() -> None:
    data = {
        "pan": "ABCDE1234F",
        "Aadhaar": "123456789012",
        "file_content": "x",
        "note": "ref ABCDE1234F",
        "nested": {"items": ["ABCDE1234F", 5], "pan": "x"},
        "count": 3,
    }
    out = mask_pii(data)
    assert out == {
        "note": "ref XXXXX1234X",
        "nested": {"items": ["XXXXX1234X", 5]},
        "count": 3,
    }


class _Applicant:
    def __str__(self) -> str:
        return "Applicant(ABCDE1234F)"


class _Plain:
    def __str__(self) -> str:
        return "plain"


def test_mask_pii_set_and_frozenset() -> None:
    assert mask_pii({"ABCDE1234F"}) == ["XXXXX1234X"]
    assert mask_pii(frozenset({"ABCDE1234F"})) == ["XXXXX1234X"]


def test_mask_pii_bytes() -> None:
    assert mask_pii(b"ABCDE1234F") == "XXXXX1234X"
    assert mask_pii(bytearray(b"x ABCDE1234F \xff")) == "x XXXXX1234X �"


def test_mask_pii_object_with_pan_in_str() -> None:
    assert mask_pii(_Applicant()) == "Applicant(XXXXX1234X)"


def test_mask_pii_object_without_pii_is_unchanged() -> None:
    obj = _Plain()
    assert mask_pii(obj) is obj


def test_mask_pii_twelve_digit_int() -> None:
    assert mask_pii(123456789012) == "XXXX XXXX 9012"
    assert mask_pii(150000) == 150000
    assert mask_pii(1.5) == 1.5
    assert mask_pii(None) is None
    assert mask_pii(True) is True


def test_mask_pii_dict_keys() -> None:
    assert mask_pii({"ABCDE1234F": 1}) == {"XXXXX1234X": 1}
    assert mask_pii({123456789012: 1, 7: 2}) == {"XXXX XXXX 9012": 1, 7: 2}


def test_mask_pii_float_aadhaar_top_level_and_nested() -> None:
    assert mask_pii(123456789012.0) == "XXXX XXXX 9012.0"
    out = mask_pii({"applicant": {"aadhaar_num": 987654321098.0}, "l": [123456789012.0]})
    assert "987654321098" not in json.dumps(out)
    assert "123456789012" not in json.dumps(out)


def test_mask_pii_decimal_aadhaar() -> None:
    assert mask_pii(Decimal("123456789012")) == "XXXX XXXX 9012"


def test_mask_pii_legit_numbers_stay_numeric() -> None:
    assert mask_pii(13.5) == 13.5
    assert isinstance(mask_pii(13.5), float)
    assert mask_pii(120) == 120
    assert mask_pii(Decimal("8884.88")) == Decimal("8884.88")
    assert mask_pii(1e15) == 1e15


def test_mask_pii_self_referencing_dict_and_list() -> None:
    d: dict[str, object] = {"k": "ABCDE1234F"}
    d["self"] = d
    out = mask_pii(d)
    assert out == {"k": "XXXXX1234X", "self": "<recursive>"}
    json.dumps(out)
    lst: list[object] = [1]
    lst.append(lst)
    assert mask_pii(lst) == [1, "<recursive>"]


def test_mask_pii_shared_non_cyclic_reference_is_not_flagged() -> None:
    shared = {"a": 1}
    assert mask_pii({"x": shared, "y": shared}) == {"x": {"a": 1}, "y": {"a": 1}}


class _Unprintable:
    def __str__(self) -> str:
        raise RuntimeError("no str")


def test_mask_pii_unprintable_object_never_raises() -> None:
    assert mask_pii(_Unprintable()) == "<unprintable>"
