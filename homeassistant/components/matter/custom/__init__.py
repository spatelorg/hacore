"""Custom Matter devices.

Every module in this package is imported, so a new device is one new module here.
A module teaches the client about its attributes at import time and lists its
entities in DISCOVERY_SCHEMAS. discovery.py imports this package, so that happens
before the client starts listening: an attribute the client cannot decode aborts
the whole subscription rather than being skipped.
"""

from importlib import import_module
from pkgutil import iter_modules

from homeassistant.const import Platform

from ..models import MatterDiscoverySchema

_MODULES = [
    import_module(f"{__name__}.{module.name}") for module in iter_modules(__path__)
]


def get_discovery_schemas() -> dict[Platform, list[MatterDiscoverySchema]]:
    """Return the discovery schemas of every custom module, per platform."""
    schemas: dict[Platform, list[MatterDiscoverySchema]] = {}
    for module in _MODULES:
        for platform, platform_schemas in module.DISCOVERY_SCHEMAS.items():
            schemas.setdefault(platform, []).extend(platform_schemas)
    return schemas
