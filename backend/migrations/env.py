"""Alembic environment: runs on the live connection passed in config.attributes["connection"].

The application owns logging (JSON + PII redaction), so this module must never call
logging.config.fileConfig or otherwise replace handlers (learned rule 1).
"""

from alembic import context

config = context.config


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is None:
        raise RuntimeError("Migrations run through src.repository.database.init_database()")
    context.configure(connection=connection, target_metadata=None)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not supported")
run_migrations_online()
