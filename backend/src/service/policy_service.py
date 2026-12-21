"""The only path to read or publish policy versions (E3-S3).

Publishing validates the document, supersedes the ACTIVE version and inserts the next one
inside the caller's transaction (never committed here), and audits the change.
"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from src.config.masking import redact_text
from src.domain.policy_validator import validate_policy
from src.repository.models.policy import PolicyVersionRow
from src.repository.policy_seed import build_version_row
from src.repository.policy_version_repository import PolicyVersionRepository
from src.repository.user_repository import UserRepository
from src.service.audit_service import AuditService
from src.service.clock_service import ClockService
from src.types.enums import AuditAction, PolicySource, PolicyStatus
from src.types.errors import NotFoundError, ValidationError
from src.types.identity import Actor
from src.types.policy_document import PolicyDocument
from src.types.policy_validation import KNOWN_DOCUMENT_TYPES
from src.types.views.policy_views import PolicyVersionDetail, PolicyVersionSummary

MIN_CHANGE_NOTE_LENGTH = 1
MAX_CHANGE_NOTE_LENGTH = 500
_ENTITY = "policy_version"
_INVALID_MESSAGE = "Policy document is invalid"
_NOTE_MESSAGE = "Change note must be 1 to 500 characters"


class PolicyService:
    def __init__(self, session: Session) -> None:
        self._versions = PolicyVersionRepository(session)
        self._users = UserRepository(session)
        self._audit = AuditService(session)
        self._clock = ClockService(session)

    def get_active(self) -> PolicyVersionDetail:
        return self._detail(self._versions.get_active())

    def get_version(self, version: int) -> PolicyVersionDetail:
        row = self._versions.get(version)
        if row is None:
            raise NotFoundError(f"Policy version {version} not found")
        return self._detail(row)

    def list_history(self) -> list[PolicyVersionSummary]:
        """Every version, newest first, without the policy documents."""
        rows = sorted(self._versions.list_all(), key=lambda row: row.version, reverse=True)
        names = self._users.display_names({row.published_by for row in rows})
        return [self._summary(row, names) for row in rows]

    def editor_document_types(self) -> dict[str, str]:
        """Known document types plus every type in any version, as code -> label (AMD-001).

        One query for all versions. Versions are merged newest first, so when versions label
        a type differently the oldest label is kept.
        """
        catalogue = dict(KNOWN_DOCUMENT_TYPES)
        for row in sorted(self._versions.list_all(), key=lambda row: row.version, reverse=True):
            for product in PolicyDocument.model_validate(row.document).products:
                for document in product.required_documents:
                    catalogue[document.document_type] = document.label
        return catalogue

    def publish(
        self, document: PolicyDocument | Mapping[str, Any], change_note: str, actor: Actor
    ) -> PolicyVersionDetail:
        """Validate, then make `document` the next ACTIVE version (the previous one SUPERSEDED).

        Raises ValidationError listing every document error and any change-note error,
        having written nothing.
        """
        note = change_note.strip()
        errors = [error.model_dump() for error in validate_policy(document)]
        if not MIN_CHANGE_NOTE_LENGTH <= len(note) <= MAX_CHANGE_NOTE_LENGTH:
            errors.append({"product_code": None, "field": "change_note", "message": _NOTE_MESSAGE})
        if errors:
            raise ValidationError(_INVALID_MESSAGE, errors=errors)
        note = redact_text(note)
        policy = (
            document
            if isinstance(document, PolicyDocument)
            else PolicyDocument.model_validate(document)
        )
        previous = self._versions.get_active().version
        row = self._versions.supersede_active_and_add(
            build_version_row(
                policy,
                version=previous + 1,
                status=PolicyStatus.ACTIVE,
                published_by=actor.user_id,
                published_at=self._clock.now_utc(),
                change_note=note,
                source=PolicySource.EDITOR,
            )
        )
        self._audit.record(
            actor.user_id,
            actor.role,
            AuditAction.POLICY_PUBLISHED,
            _ENTITY,
            str(row.version),
            f"Policy version {row.version} published: {note}",
            row.version,
            changes={"change_note": note, "superseded_version": previous},
        )
        return self._detail(row)

    def _summary(self, row: PolicyVersionRow, names: dict[str, str]) -> PolicyVersionSummary:
        return PolicyVersionSummary(
            version=row.version,
            status=PolicyStatus(row.status),
            published_by=row.published_by,
            published_by_name=names.get(row.published_by),
            published_at=row.published_at,
            change_note=row.change_note,
            source=PolicySource(row.source),
        )

    def _detail(self, row: PolicyVersionRow) -> PolicyVersionDetail:
        names = self._users.display_names({row.published_by})
        return PolicyVersionDetail.of(
            self._summary(row, names), PolicyDocument.model_validate(row.document)
        )
