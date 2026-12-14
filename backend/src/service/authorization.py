"""Service-level role checks: every service enforces its own role rule (defence in depth)."""

from src.types.enums import Role
from src.types.errors import ForbiddenError
from src.types.identity import Actor


def require_role(actor: Actor, role: Role) -> None:
    """Raise ForbiddenError (details.required_roles) unless the actor holds `role`."""
    if actor.role is not role:
        raise ForbiddenError("Operation not permitted", required_roles=[role.value])
