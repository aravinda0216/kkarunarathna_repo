"""Read-model DTOs match api-contracts.schema.json field-for-field (component-map rule 5)."""

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.repository.document_repository import DocumentRepository
from src.repository.models.application import ApplicationStateHistory
from src.service.application_state_service import ApplicationStateService
from src.service.clock_service import ClockService
from src.types.enums import ApplicationState, DocumentStatus, PolicySource, PolicyStatus, Role
from src.types.identity import Actor
from src.types.policy_document import PolicyDocument
from src.types.views.application_views import DocumentView, TimelineEntry
from src.types.views.audit_views import AuditEntryView
from src.types.views.clock_views import BusinessDateView
from src.types.views.identity_views import ApplicantProfileView, UserView
from src.types.views.loan_views import DisbursementView, RepaymentView
from src.types.views.policy_views import PolicyVersionDetail, PolicyVersionSummary
from tests.factories.applications import NOW, make_application, seed_prerequisites

SCHEMAS = json.loads(
    (Path(__file__).resolve().parents[4] / "specs/design/api-contracts.schema.json").read_text()
)["components"]["schemas"]


def _properties(name: str) -> set[str]:
    schema = SCHEMAS[name]
    if "allOf" in schema:
        merged: set[str] = set()
        for part in schema["allOf"]:
            merged |= (
                set(part["properties"])
                if "properties" in part
                else _properties(part["$ref"].rsplit("/", 1)[1])
            )
        return merged
    return set(schema["properties"])


@pytest.mark.parametrize(
    "view",
    [
        UserView,
        ApplicantProfileView,
        BusinessDateView,
        AuditEntryView,
        PolicyVersionSummary,
        DocumentView,
        TimelineEntry,
        DisbursementView,
        RepaymentView,
    ],
)
def test_fields_equal_the_contract(view: type[BaseModel]) -> None:
    assert set(view.model_fields) == _properties(view.__name__)


def test_required_fields_are_a_subset_of_the_contract_required_fields() -> None:
    for view in (UserView, BusinessDateView, AuditEntryView, PolicyVersionSummary):
        required = {k for k, f in view.model_fields.items() if f.is_required()}
        assert required <= set(SCHEMAS[view.__name__]["required"])


def test_policy_version_detail_flattens_the_summary_and_the_document() -> None:
    document = PolicyDocument.model_validate_json(
        (Path(__file__).resolve().parents[2] / "fixtures" / "policy_v1.json").read_text()
    )
    summary = PolicyVersionSummary(
        version=1,
        status=PolicyStatus.ACTIVE,
        published_by="system",
        published_by_name=None,
        published_at=datetime(2026, 12, 12),
        change_note="seed",
        source=PolicySource.SEED,
    )
    detail = PolicyVersionDetail.of(summary, document)
    dumped = detail.model_dump(mode="json")
    assert set(dumped) == _properties("PolicyVersionDetail")
    assert dumped["document"]["products"][0]["annual_rate"] == "13.50"
    assert dumped["status"] == "ACTIVE"
    assert dumped["source"] == "SEED"
    assert dumped["published_at"] == "2026-12-12T00:00:00"
    assert dumped["published_by_name"] is None
    assert json.loads(detail.model_dump_json())["version"] == 1


def test_money_serialises_as_a_two_decimal_string() -> None:
    view = ApplicantProfileView(
        full_name="A",
        date_of_birth=date(1990, 1, 1),
        declared_monthly_income=Decimal("85000"),
        pan_masked="XXXXX0000X",
        aadhaar_masked="XXXX XXXX 0000",
    )
    assert view.model_dump(mode="json")["declared_monthly_income"] == "85000.00"


def test_document_and_timeline_views_build_from_rows(session: Session) -> None:
    seed_prerequisites(session)
    ClockService(session).initialise(date(2026, 12, 12))
    application = make_application(session, state="AUTO_APPROVED")
    document = DocumentRepository(session).create_checklist(application.id, ["ID_PROOF"], NOW)[0]
    view = DocumentView.model_validate(document)
    assert (view.status, view.position, view.filename) == (DocumentStatus.PENDING, 1, None)
    service = ApplicationStateService(session)
    entry: ApplicationStateHistory = service.transition(
        application,
        ApplicationState.DOCS_PENDING,
        Actor(user_id="u-underwriter", role=Role.UNDERWRITER, display_name="V"),
    )
    timeline = TimelineEntry.model_validate(entry)
    assert (timeline.from_state, timeline.to_state) == (
        ApplicationState.AUTO_APPROVED,
        ApplicationState.DOCS_PENDING,
    )
