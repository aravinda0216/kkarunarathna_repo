"""ORM models. Every module in this package is imported so Base.metadata is complete."""

import importlib
import pkgutil

for _module in pkgutil.iter_modules(__path__):
    importlib.import_module(f"{__name__}.{_module.name}")
