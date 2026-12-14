"""Identity value objects (system-design 3.1: Actor)."""

from pydantic import BaseModel, ConfigDict

from src.types.enums import Role


class Actor(BaseModel):
    """The signed-in user performing an action."""

    model_config = ConfigDict(frozen=True)

    user_id: str
    role: Role
    display_name: str
