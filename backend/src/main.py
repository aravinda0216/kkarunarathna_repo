"""ASGI entry point: `uvicorn src.main:app`. Startup work happens in the lifespan, not here."""

from src.api.app import create_app

app = create_app()
