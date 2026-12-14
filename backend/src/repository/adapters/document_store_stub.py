"""Metadata-only document store: returns a deterministic reference and discards the bytes.

The content is neither stored, logged nor returned (G7); only the slot it belongs to is named.
"""


class DocumentStoreStub:
    """Satisfies `DocumentStorePort`."""

    def store(self, application_id: str, document_type: str, content: bytes) -> str:
        del content
        return f"stub://documents/{application_id}/{document_type}"
