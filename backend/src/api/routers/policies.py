"""EP-10..EP-14, EP-36: browse, validate and publish policy versions (E4-S1)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy.orm import Session

from src.api.dependencies import get_session, page_params, require_roles
from src.api.schemas.policy import (
    PolicyEditorMetadata,
    PolicyPublishRequest,
    PolicyValidateRequest,
    PolicyValidationResult,
    wire_format_errors,
)
from src.service.policy_service import PolicyService
from src.types.enums import Role
from src.types.errors import ValidationError
from src.types.identity import Actor
from src.types.pagination import Page, PageParams
from src.types.policy_document import RequiredDocument
from src.types.policy_validation import (
    KNOWN_DOCUMENT_TYPES,
    REQUIRED_REASON_CODES,
    validate_policy,
)
from src.types.views.policy_views import PolicyVersionDetail, PolicyVersionSummary

router = APIRouter(prefix="/api/v1/policies", tags=["policies"])

_READERS = require_roles(Role.POLICY_MANAGER, Role.ADMIN, Role.UNDERWRITER)
_EDITOR_READERS = require_roles(Role.POLICY_MANAGER, Role.ADMIN)
_MANAGER = require_roles(Role.POLICY_MANAGER)


def get_policy_service(session: Annotated[Session, Depends(get_session)]) -> PolicyService:
    return PolicyService(session)


Service = Annotated[PolicyService, Depends(get_policy_service)]
VersionNumber = Annotated[int, Path(ge=1)]


@router.get("")
def list_policies(
    _actor: Annotated[Actor, Depends(_READERS)],
    params: Annotated[PageParams, Depends(page_params)],
    service: Service,
) -> Page[PolicyVersionSummary]:
    history = service.list_history()
    window = history[params.offset : params.offset + params.limit]
    return Page(items=window, total=len(history), limit=params.limit, offset=params.offset)


@router.get("/active")
def read_active_policy(
    _actor: Annotated[Actor, Depends(_READERS)], service: Service
) -> PolicyVersionDetail:
    return service.get_active()


@router.get("/editor-metadata")
def read_editor_metadata(
    _actor: Annotated[Actor, Depends(_EDITOR_READERS)], service: Service
) -> PolicyEditorMetadata:
    catalogue = dict(KNOWN_DOCUMENT_TYPES)
    for summary in service.list_history():
        document = service.get_version(summary.version).model_dump(mode="json")["document"]
        for product in document["products"]:
            for doc in product["required_documents"]:
                catalogue[doc["document_type"]] = doc["label"]
    return PolicyEditorMetadata(
        required_reason_codes=list(REQUIRED_REASON_CODES),
        document_types=[
            RequiredDocument(document_type=code, label=label)
            for code, label in sorted(catalogue.items())
        ],
    )


@router.get("/{version}")
def read_policy_version(
    version: VersionNumber, _actor: Annotated[Actor, Depends(_READERS)], service: Service
) -> PolicyVersionDetail:
    return service.get_version(version)


@router.post("/validate")
def validate_policy_document(
    body: PolicyValidateRequest, _actor: Annotated[Actor, Depends(_MANAGER)]
) -> PolicyValidationResult:
    errors = wire_format_errors(body.document) + validate_policy(body.document)
    return PolicyValidationResult(valid=not errors, errors=errors)


@router.post("", status_code=201)
def publish_policy(
    body: PolicyPublishRequest,
    response: Response,
    service: Service,
    actor: Annotated[Actor, Depends(_MANAGER)],
) -> PolicyVersionSummary:
    wire_errors = wire_format_errors(body.document)
    if wire_errors:
        raise ValidationError(
            "Policy document is invalid", errors=[error.model_dump() for error in wire_errors]
        )
    published = service.publish(body.document, body.change_note, actor)
    summary = PolicyVersionSummary.model_validate(published.model_dump())
    response.headers["Location"] = f"/api/v1/policies/{summary.version}"
    return summary
