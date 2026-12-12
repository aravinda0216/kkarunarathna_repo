"""Startup sequence (system-design 7.4): configure logging, then run startup steps in order."""

import importlib
import logging
import pkgutil
import re
from types import ModuleType

from src.config.logging_config import configure_logging
from src.config.settings import Settings
from src.repository.database import SessionLocal

logger = logging.getLogger(__name__)

_STEP_NAME = re.compile(r"^s\d{2}_")
_STEPS_PACKAGE = "src.service.startup"


def discover_steps(package_name: str = _STEPS_PACKAGE) -> list[ModuleType]:
    """Import every sNN_* module of the package, in filename order."""
    package = importlib.import_module(package_name)
    names = sorted(
        info.name for info in pkgutil.iter_modules(package.__path__) if _STEP_NAME.match(info.name)
    )
    return [importlib.import_module(f"{package_name}.{name}") for name in names]


def startup(settings: Settings | None = None) -> None:
    """Run all startup steps, each in its own session and transaction."""
    settings = settings or Settings()
    configure_logging(settings)
    steps = discover_steps()
    for step in steps:
        with SessionLocal() as session:
            try:
                step.run(session, settings)
                session.commit()
            except Exception:
                session.rollback()
                raise
        logger.info("startup step complete: %s", step.__name__.rsplit(".", 1)[-1])
    logger.info("startup complete: %d steps", len(steps))
