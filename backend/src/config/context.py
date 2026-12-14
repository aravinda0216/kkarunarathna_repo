"""Request-scoped context: the correlation id carried by every log record."""

from contextvars import ContextVar, Token

correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def get_correlation_id() -> str | None:
    """Return the correlation id bound to the current context, if any."""
    return correlation_id_var.get()


def set_correlation_id(value: str | None) -> Token[str | None]:
    """Bind a correlation id; the returned token resets the previous value."""
    return correlation_id_var.set(value)
