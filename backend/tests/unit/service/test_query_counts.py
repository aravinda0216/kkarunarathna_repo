"""Read paths issue a bounded number of SQL statements, independent of row count (no N+1)."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from src.repository.document_repository import DocumentRepository
from src.repository.models.application import CreditScore
from src.service.application_query_service import ApplicationQueryService
from src.service.policy_service import PolicyService
from tests.factories.admin import ADMIN, seed_admin_world
from tests.factories.applications import NOW, make_application, make_decision, next_id
from tests.factories.policy import seed_policy_dict

LIST_BOUND = 6
METADATA_BOUND = 2


@contextmanager
def counted(session: Session) -> Iterator[list[str]]:
    """Every statement the session's connection executes inside the block."""
    statements: list[str] = []

    def record(*args: Any) -> None:
        statements.append(str(args[2]))

    bind = session.connection()
    event.listen(bind, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(bind, "before_cursor_execute", record)


def _add_applications(session: Session, count: int) -> None:
    documents = DocumentRepository(session)
    for index in range(count):
        app = make_application(session, state="MANUAL_REVIEW")
        session.add(make_decision(session, app.id, "MANUAL_REVIEW"))
        session.add(
            CreditScore(
                id=next_id(session, "SCO"),
                application_id=app.id,
                score=600 + index,
                inputs={},
                created_at=NOW,
            )
        )
        documents.create_checklist(app.id, ["PAN_CARD", "SALARY_SLIP"], NOW)
    session.flush()
    session.expire_all()


def _statements_for(session: Session, action: Callable[[], object]) -> int:
    with counted(session) as statements:
        action()
    return len(statements)


@pytest.mark.parametrize("count", [1, 15])
def test_list_applications_query_count_does_not_grow_with_rows(
    session: Session, count: int
) -> None:
    seed_admin_world(session)
    _add_applications(session, count)
    service = ApplicationQueryService(session)
    page = service.list_applications(ADMIN, limit=50)
    assert page.total == count
    assert all(item.score is not None for item in page.items)
    assert all(item.document_counts.total == 2 for item in page.items)
    session.expire_all()
    assert (
        _statements_for(session, lambda: service.list_applications(ADMIN, limit=50)) <= LIST_BOUND
    )


def _publish(session: Session, versions: int) -> None:
    service = PolicyService(session)
    for index in range(versions):
        document = seed_policy_dict()
        document["products"][0]["required_documents"].append(
            {"document_type": f"EXTRA_{index}", "label": f"Extra {index}"}
        )
        service.publish(document, f"v{index + 2}", ADMIN)
    session.expire_all()


@pytest.mark.parametrize("versions", [0, 6])
def test_editor_document_types_query_count_does_not_grow_with_versions(
    session: Session, versions: int
) -> None:
    seed_admin_world(session)
    _publish(session, versions)
    service = PolicyService(session)
    catalogue = service.editor_document_types()
    assert {f"EXTRA_{index}" for index in range(versions)} <= set(catalogue)
    session.expire_all()
    assert _statements_for(session, service.editor_document_types) <= METADATA_BOUND
