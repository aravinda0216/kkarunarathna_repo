"""AdminService enforces the ADMIN role itself, before any lookup or write (E10-S1).

The router dependency is a second line of defence, not the only one: any caller that
constructs the service directly is held to the same rule.
"""

from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.repository.models.application import Application, ApplicationStateHistory, Override
from src.repository.models.audit import AuditLogEntry
from src.repository.models.decision import Decision
from src.service.admin_service import AdminService
from src.types.enums import ApplicationState, Role
from src.types.errors import ForbiddenError
from src.types.identity import Actor
from tests.factories.admin import seed_admin_world
from tests.factories.applications import make_application, make_decision

NON_ADMIN_ROLES = [role for role in Role if role is not Role.ADMIN]
COMMENT = "Salary credit history verified manually"


def _actor(role: Role) -> Actor:
    return Actor(user_id=f"u-{role.value.lower()}", role=role, display_name=role.value.title())


def _counts(session: Session) -> dict[str, int]:
    models: tuple[type[Any], ...] = (
        Override,
        Decision,
        AuditLogEntry,
        ApplicationStateHistory,
        Application,
    )
    return {m.__name__: session.scalar(select(func.count()).select_from(m)) or 0 for m in models}


@pytest.fixture
def service(session: Session) -> AdminService:
    seed_admin_world(session)
    return AdminService(session)


@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_list_applications_refuses_every_non_admin_role(service: AdminService, role: Role) -> None:
    with pytest.raises(ForbiddenError) as raised:
        service.list_applications(_actor(role))
    assert raised.value.required_roles == ["ADMIN"]


@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_override_refuses_every_non_admin_role_without_writing(
    service: AdminService, session: Session, role: Role
) -> None:
    app = make_application(session, state=ApplicationState.AUTO_REJECTED.value)
    session.add(make_decision(session, app.id, "AUTO_REJECT", reason_codes=["R-SCR-01"]))
    session.flush()
    before = _counts(session)
    with pytest.raises(ForbiddenError) as raised:
        service.override(app.id, "O-OVR-01", COMMENT, _actor(role))
    assert raised.value.required_roles == ["ADMIN"]
    assert _counts(session) == before
    stored = session.get(Application, app.id)
    assert stored is not None
    assert stored.state == ApplicationState.AUTO_REJECTED.value


@pytest.mark.parametrize("role", NON_ADMIN_ROLES)
def test_role_is_checked_before_the_application_lookup(service: AdminService, role: Role) -> None:
    with pytest.raises(ForbiddenError):
        service.override("APP-DOES-NOT-EXIST", "O-OVR-01", COMMENT, _actor(role))
