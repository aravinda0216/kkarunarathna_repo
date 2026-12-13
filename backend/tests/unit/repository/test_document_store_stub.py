"""E6-S1 AC1: the document store stub keeps a reference only, never the content."""

from src.repository.adapters.document_store_stub import DocumentStoreStub
from src.types.ports import DocumentStorePort

CONTENT = b"%PDF-1.7 SECRET-PAN-ABCDE1234F"


def test_stub_satisfies_the_port() -> None:
    assert isinstance(DocumentStoreStub(), DocumentStorePort)


def test_reference_is_deterministic_and_names_the_slot() -> None:
    stub = DocumentStoreStub()
    first = stub.store("APP-000001", "ID_PROOF", CONTENT)
    assert first == stub.store("APP-000001", "ID_PROOF", b"other bytes")
    assert first != stub.store("APP-000001", "ADDRESS_PROOF", CONTENT)
    assert "APP-000001" in first
    assert "ID_PROOF" in first


def test_content_is_not_kept_or_echoed() -> None:
    stub = DocumentStoreStub()
    reference = stub.store("APP-000001", "ID_PROOF", CONTENT)
    assert b"SECRET" not in reference.encode()
    assert CONTENT not in [v for v in vars(stub).values() if isinstance(v, bytes)]
    assert "SECRET" not in repr(vars(stub))
