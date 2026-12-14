"""Document checklist rows (E5-S1 AC4)."""

from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.repository.ids import IdSequenceRepository
from src.repository.models.document import Document
from src.types.enums import DocumentStatus
from src.types.errors import NotFoundError
from src.types.policy_document import RequiredDocument

_DOCUMENT_PREFIX = "DOC"


def _label_for(document_type: str) -> str:
    return document_type.replace("_", " ").capitalize()


class DocumentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._ids = IdSequenceRepository(session)

    def create_checklist(
        self,
        application_id: str,
        document_types: Sequence[str | RequiredDocument],
        created_at: datetime | None = None,
    ) -> list[Document]:
        """One PENDING document per type, positions 1..n in input order.

        A bare type string gets a label derived from the type; pass `RequiredDocument`
        to copy the policy's label. A duplicate type violates the unique index.
        `created_at` comes from the caller's clock; when omitted the database stamps it.
        """
        stamp: Any = created_at if created_at is not None else func.current_timestamp()
        documents: list[Document] = []
        for position, item in enumerate(document_types, start=1):
            required = (
                item
                if isinstance(item, RequiredDocument)
                else RequiredDocument(document_type=item, label=_label_for(item))
            )
            documents.append(
                Document(
                    id=self._ids.next_id(_DOCUMENT_PREFIX),
                    application_id=application_id,
                    document_type=required.document_type,
                    label=required.label,
                    position=position,
                    status=DocumentStatus.PENDING.value,
                    created_at=stamp,
                )
            )
        self._session.add_all(documents)
        self._session.flush()
        return documents

    def update_status(
        self,
        document_id: str,
        status: DocumentStatus | str,
        rejection_reason: str | None = None,
        filename: str | None = None,
        size_bytes: int | None = None,
        uploaded_at: datetime | None = None,
    ) -> Document:
        """Record a document's status.

        `rejection_reason` always replaces the stored one (so a re-upload clears it). The
        upload metadata is overwritten only when given, so verifying or rejecting a document
        keeps the filename, size and upload time it was uploaded with.
        """
        document = self._session.get(Document, document_id)
        if document is None:
            raise NotFoundError("Document not found")
        document.status = DocumentStatus(status).value
        document.rejection_reason = rejection_reason
        if filename is not None:
            document.filename = filename
        if size_bytes is not None:
            document.size_bytes = size_bytes
        if uploaded_at is not None:
            document.uploaded_at = uploaded_at
        self._session.flush()
        return document

    def list_for_application(self, application_id: str) -> list[Document]:
        """One application's checklist in position order."""
        return self.list_for_applications([application_id])[application_id]

    def list_for_applications(self, application_ids: Collection[str]) -> dict[str, list[Document]]:
        """Checklists of many applications in one query, each in position order."""
        grouped: dict[str, list[Document]] = {
            application_id: [] for application_id in application_ids
        }
        if not grouped:
            return grouped
        rows = self._session.scalars(
            select(Document)
            .where(Document.application_id.in_(grouped))
            .order_by(Document.application_id, Document.position)
        )
        for document in rows:
            grouped[document.application_id].append(document)
        return grouped
