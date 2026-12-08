"""Connector registry. Connectors self-register with ``@register("type_name")``."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

from ci_scraper.errors import ConfigError

if TYPE_CHECKING:
    from ci_scraper.connectors.base import Connector

_REGISTRY: dict[str, type["Connector"]] = {}


def register(type_name: str):
    def deco(cls):
        if type_name in _REGISTRY and _REGISTRY[type_name] is not cls:
            raise ValueError(f"Connector type '{type_name}' is already registered")
        cls.type_name = type_name
        _REGISTRY[type_name] = cls
        return cls

    return deco


def _load_builtins() -> None:
    importlib.import_module("ci_scraper.connectors")


def load_plugins(modules: list[str]) -> None:
    """Import extra modules (from a client config's ``plugins``) so they can register connectors."""
    for name in modules:
        try:
            importlib.import_module(name)
        except ImportError as e:
            raise ConfigError(f"Could not import plugin module '{name}': {e}") from e


def get_connector(type_name: str) -> type["Connector"]:
    _load_builtins()
    try:
        return _REGISTRY[type_name]
    except KeyError:
        raise ConfigError(
            f"Unknown source type '{type_name}'. Available: {', '.join(sorted(_REGISTRY))}"
        ) from None


def available() -> dict[str, type["Connector"]]:
    _load_builtins()
    return dict(sorted(_REGISTRY.items()))
