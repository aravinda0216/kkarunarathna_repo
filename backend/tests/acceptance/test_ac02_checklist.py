"""AC-02 / BR-16 (E5-S4 AC3, AC4): the checklist and version pin of an application."""

import pytest
from sqlalchemy.orm import Session

from src.service.application_service import ApplicationService
from src.service.policy_service import PolicyService
from src.types.enums import DocumentStatus
from src.types.policy_document import PolicyDocument
from tests.factories.intake import APPLICANT, POLICY_MANAGER, command, seed_intake
from tests.factories.policy import edited_policy, seed_policy_dict

pytestmark = pytest.mark.ac("AC-02")

PERSONAL_V2_DOCUMENTS = [
    {"document_type": "ID_PROOF", "label": "ID proof"},
    {"document_type": "PAYSLIP_LATEST", "label": "Latest payslip"},
]


def _required() -> list[tuple[str, str]]:
    document = PolicyDocument.model_validate(seed_policy_dict())
    personal = next(product for product in document.products if product.code == "PERSONAL")
    return [(item.document_type, item.label) for item in personal.required_documents]


def test_checklist_matches_the_pinned_products_required_documents_all_pending(
    session: Session,
) -> None:
    seed_intake(session)
    detail = ApplicationService(session).submit(APPLICANT, command())
    expected = _required()
    assert [(d.document_type, d.label) for d in detail.documents] == expected
    assert [d.position for d in detail.documents] == list(range(1, len(expected) + 1))
    assert {d.status for d in detail.documents} == {DocumentStatus.PENDING}
    assert detail.document_counts.pending == detail.document_counts.total == len(expected)


def test_each_product_gets_its_own_required_documents(session: Session) -> None:
    seed_intake(session)
    document = PolicyDocument.model_validate(seed_policy_dict())
    for product in document.products:
        detail = ApplicationService(session).submit(
            APPLICANT, command(product_code=product.code, amount=product.min_amount)
        )
        assert [d.document_type for d in detail.documents] == [
            item.document_type for item in product.required_documents
        ]


def test_published_version_does_not_change_an_existing_checklist_or_pin(session: Session) -> None:
    seed_intake(session)
    service = ApplicationService(session)
    first = service.submit(APPLICANT, command())
    assert first.policy_version == 1

    published = PolicyService(session).publish(
        edited_policy(required_documents=PERSONAL_V2_DOCUMENTS), "Slimmer checklist", POLICY_MANAGER
    )
    assert published.version == 2  # type: ignore[attr-defined]

    second = service.submit(APPLICANT, command())
    assert second.policy_version == 2
    assert [d.document_type for d in second.documents] == [
        item["document_type"] for item in PERSONAL_V2_DOCUMENTS
    ]
    from src.service.application_query_service import ApplicationQueryService

    reread = ApplicationQueryService(session).get(first.id, APPLICANT)
    assert reread.policy_version == 1
    assert [(d.document_type, d.label) for d in reread.documents] == _required()
    assert reread.decision.policy_version == 1
