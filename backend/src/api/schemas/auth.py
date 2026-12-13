"""Request body of EP-03 (responses reuse src.types.views.identity_views)."""

from pydantic import BaseModel, ConfigDict, Field


class SignInRequest(BaseModel):
    """`user_id` is required and nothing else is accepted, so a role can never be smuggled in."""

    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(min_length=1)
