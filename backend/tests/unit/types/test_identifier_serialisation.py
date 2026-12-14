"""Raw PAN/Aadhaar never leave a model through any serialisation path (learned rule 1).

Every path a model can be rendered by is exercised, and the emitted text is scanned for the
raw identifiers in every accepted spelling. Only an explicit `get_secret_value()` unwraps them.
"""

import copy
import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from src.repository.identity_seed import ApplicantProfileSeed, IdentitySeed
from src.types.money import Money
from src.types.views.application_views import SubmitApplicationCommand

RAW_PAN = "TRLPA0002K"
RAW_AADHAAR = "800000000101"


def _command() -> SubmitApplicationCommand:
    return SubmitApplicationCommand(
        product_code="PERSONAL",
        amount=Money("500000.00"),
        tenure_months=36,
        declared_monthly_income=Money("120000.00"),
        date_of_birth=date(1986, 3, 1),
        pan=RAW_PAN,
        aadhaar=RAW_AADHAAR,
    )


def _profile() -> ApplicantProfileSeed:
    return ApplicantProfileSeed(
        user_id="USR-0001",
        full_name="Asha Rao",
        date_of_birth=date(1986, 3, 1),
        pan=RAW_PAN,
        aadhaar=RAW_AADHAAR,
        declared_monthly_income=Money("120000.00"),
    )


def _seed() -> IdentitySeed:
    return IdentitySeed(users=[], applicant_profiles=[_profile()])


MODELS: dict[str, Callable[[], BaseModel]] = {
    "SubmitApplicationCommand": _command,
    "ApplicantProfileSeed": _profile,
    "IdentitySeed": _seed,
}

RENDERERS: dict[str, Callable[[BaseModel], object]] = {
    "model_dump": lambda m: m.model_dump(),
    "model_dump_json_mode": lambda m: m.model_dump(mode="json"),
    "model_dump_json": lambda m: m.model_dump_json(),
    "dict()": lambda m: dict(m),
    "vars()": lambda m: vars(m),
    "repr": repr,
    "str": str,
    "format": lambda m: f"{m}",
    "model_copy": lambda m: m.model_copy().model_dump(),
    "deepcopy": lambda m: copy.deepcopy(m).model_dump(),
    "json.dumps(default=str)": lambda m: json.dumps(m.model_dump(), default=str),
}


def _emitted_text(value: object) -> str:
    """The text a logger or JSON encoder would produce, including nested reprs."""
    if isinstance(value, str):
        return value
    return repr(value) + json.dumps(value, default=repr)


def _leaks(text: str) -> list[str]:
    compact = text.upper().replace(" ", "").replace("-", "")
    return [raw for raw in (RAW_PAN, RAW_AADHAAR) if raw in compact]


@pytest.mark.parametrize("model_name", sorted(MODELS))
@pytest.mark.parametrize("renderer", sorted(RENDERERS))
def test_no_serialisation_path_emits_raw_identifiers(model_name: str, renderer: str) -> None:
    emitted = RENDERERS[renderer](MODELS[model_name]())
    assert _leaks(_emitted_text(emitted)) == []


@pytest.mark.parametrize("model_name", ["SubmitApplicationCommand", "ApplicantProfileSeed"])
def test_raw_identifiers_are_reachable_only_by_explicit_unwrap(model_name: str) -> None:
    model: Any = MODELS[model_name]()
    assert model.pan.get_secret_value() == RAW_PAN
    assert model.aadhaar.get_secret_value() == RAW_AADHAAR


def test_validation_errors_do_not_echo_raw_identifiers() -> None:
    """str/repr and the input-free renderings the API and policy validator use stay clean.

    `errors(include_input=True)` is excluded on purpose: it returns the caller's own input
    rather than anything held by a model, and no code path in src/ renders it.
    """
    with pytest.raises(PydanticValidationError) as raised:
        ApplicantProfileSeed(
            user_id="USR-0001",
            full_name="Asha Rao",
            date_of_birth=date(1986, 3, 1),
            pan="trlpa0002k-bad",
            aadhaar="8000 0000 0101 9",
            declared_monthly_income=Decimal("1.00"),
        )
    error = raised.value
    text = "".join(
        [
            str(error),
            repr(error),
            error.json(include_input=False),
            json.dumps(error.errors(include_input=False), default=repr),
        ]
    )
    assert "TRLPA0002K" not in text.upper()
    assert "8000 0000 0101" not in text
    assert {e["loc"][0] for e in raised.value.errors()} == {"pan", "aadhaar"}
