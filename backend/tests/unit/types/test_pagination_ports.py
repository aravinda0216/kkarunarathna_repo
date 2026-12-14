from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.types.money import Money
from src.types.pagination import Page, PageParams
from src.types.ports import BureauPort, DisbursementRailPort, DocumentStorePort


def test_page_params_defaults_and_bounds() -> None:
    params = PageParams()
    assert (params.limit, params.offset) == (50, 0)
    with pytest.raises(ValidationError):
        PageParams(limit=201)
    with pytest.raises(ValidationError):
        PageParams(offset=-1)


def test_page_generic_envelope() -> None:
    page = Page[int](items=[1, 2], total=2, limit=50, offset=0)
    assert page.model_dump() == {"items": [1, 2], "total": 2, "limit": 50, "offset": 0}


class FakeBureau:
    def fetch_report(self, pan: str) -> dict[str, object]:
        return {"pan": pan}


class FakeStore:
    def store(self, application_id: str, document_type: str, content: bytes) -> str:
        return f"{application_id}/{document_type}/{len(content)}"


class FakeRail:
    def send(self, loan_id: str, amount: Money, funding_source: str) -> str:
        return f"{loan_id}:{amount}:{funding_source}"


def test_ports_are_structural_protocols() -> None:
    assert isinstance(FakeBureau(), BureauPort)
    assert isinstance(FakeStore(), DocumentStorePort)
    assert isinstance(FakeRail(), DisbursementRailPort)
    assert not isinstance(object(), BureauPort)
    assert FakeBureau().fetch_report("X") == {"pan": "X"}
    assert FakeStore().store("A", "PAN", b"ab") == "A/PAN/2"
    assert FakeRail().send("L", Money(Decimal("1")), "NEFT-STUB") == "L:1.00:NEFT-STUB"
