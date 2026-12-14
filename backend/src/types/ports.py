"""Adapter protocols for external systems (all stubbed in v1)."""

from typing import Protocol, runtime_checkable

from src.types.money import Money


@runtime_checkable
class BureauPort(Protocol):
    """Credit bureau lookup."""

    def fetch_report(self, pan: str) -> dict[str, object]: ...


@runtime_checkable
class DocumentStorePort(Protocol):
    """Document storage."""

    def store(self, application_id: str, document_type: str, content: bytes) -> str: ...


@runtime_checkable
class DisbursementRailPort(Protocol):
    """Payment rail used for loan disbursement."""

    def send(self, loan_id: str, amount: Money, funding_source: str) -> str: ...
