"""E5-S1 AC4 / F096: checklist creation and document status recording."""

import re
from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.repository.document_repository import DocumentRepository
from src.repository.models.document import Document
from src.types.enums import DocumentStatus
from src.types.errors import NotFoundError
from src.types.policy_document import RequiredDocument
from tests.factories.applications import NOW, make_application, seed_prerequisites

TYPES = ["ID_PROOF", "ADDRESS_PROOF", "SALARY_SLIPS_3M", "BANK_STATEMENT_6M"]
UPLOADED = datetime(2026, 12, 12, 10, 20, 0)


@pytest.fixture
def db(session: Session) -> Session:
    seed_prerequisites(session)
    return session


def _rows(db: Session, application_id: str) -> list[Document]:
    return list(
        db.query(Document)
        .filter(Document.application_id == application_id)
        .order_by(Document.position)
    )


def test_checklist_has_one_pending_document_per_type_in_order(db: Session) -> None:
    application = make_application(db)
    created = DocumentRepository(db).create_checklist(application.id, list(TYPES), NOW)
    assert [d.document_type for d in created] == TYPES
    rows = _rows(db, application.id)
    assert [d.document_type for d in rows] == TYPES
    assert [d.position for d in rows] == [1, 2, 3, 4]
    assert all(d.status == "PENDING" and d.label and re.fullmatch(r"DOC-\d{6}", d.id) for d in rows)
    assert all(d.filename is None and d.size_bytes is None and d.uploaded_at is None for d in rows)
    assert rows[0].label == "Id proof"
    assert rows[0].created_at == NOW


def test_policy_labels_are_copied_when_required_documents_are_given(db: Session) -> None:
    application = make_application(db)
    required = [RequiredDocument(document_type="ID_PROOF", label="ID proof")]
    created = DocumentRepository(db).create_checklist(application.id, required, NOW)
    assert created[0].label == "ID proof"


def test_created_at_defaults_to_the_database_clock(db: Session) -> None:
    application = make_application(db)
    DocumentRepository(db).create_checklist(application.id, ["ID_PROOF"])
    assert db.execute(text("SELECT created_at FROM documents")).scalar() is not None


def test_duplicate_types_and_second_checklists_are_rejected_without_partial_rows(
    db: Session,
) -> None:
    repository = DocumentRepository(db)
    first, second = make_application(db), make_application(db)
    repository.create_checklist(first.id, TYPES, NOW)
    db.commit()
    with pytest.raises(Exception, match="UNIQUE"):
        repository.create_checklist(first.id, ["ID_PROOF"], NOW)
    db.rollback()
    with pytest.raises(Exception, match="UNIQUE"):
        repository.create_checklist(second.id, ["ID_PROOF", "ID_PROOF"], NOW)
    db.rollback()
    assert len(_rows(db, first.id)) == 4
    assert _rows(db, second.id) == []


def _update(repository: DocumentRepository, document_id: str, **values: object) -> None:
    repository.update_status(document_id, **values)  # type: ignore[arg-type]


def test_update_status_records_status_reason_and_upload_metadata(db: Session) -> None:
    repository = DocumentRepository(db)
    application = make_application(db)
    document = repository.create_checklist(application.id, TYPES, NOW)[2]
    repository.update_status(
        document.id,
        DocumentStatus.UPLOADED,
        filename="slips.pdf",
        size_bytes=482113,
        uploaded_at=UPLOADED,
    )
    assert (document.status, document.filename, document.size_bytes, document.uploaded_at) == (
        "UPLOADED",
        "slips.pdf",
        482113,
        UPLOADED,
    )
    repository.update_status(
        document.id, DocumentStatus.REJECTED, rejection_reason="October slip missing"
    )
    assert (document.status, document.rejection_reason) == ("REJECTED", "October slip missing")
    assert (document.filename, document.size_bytes, document.uploaded_at) == (
        "slips.pdf",
        482113,
        UPLOADED,
    )
    reupload = UPLOADED + timedelta(minutes=5)
    repository.update_status(
        document.id, "UPLOADED", filename="slips2.pdf", size_bytes=500000, uploaded_at=reupload
    )
    assert (document.status, document.rejection_reason, document.filename) == (
        "UPLOADED",
        None,
        "slips2.pdf",
    )
    assert (document.size_bytes, document.uploaded_at) == (500000, reupload)
    others = [d for d in _rows(db, application.id) if d.id != document.id]
    assert all(d.status == "PENDING" for d in others)


def test_update_status_rejects_unknown_status_and_unknown_documents(db: Session) -> None:
    repository = DocumentRepository(db)
    application = make_application(db)
    document = repository.create_checklist(application.id, TYPES, NOW)[0]
    with pytest.raises(ValueError, match="BOGUS"):
        repository.update_status(document.id, "BOGUS")
    with pytest.raises(NotFoundError):
        repository.update_status("DOC-999999", DocumentStatus.VERIFIED)
