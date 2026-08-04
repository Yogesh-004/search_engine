from __future__ import annotations

from typing import Any

import httpx

from shared.connectors.base import BaseConnector

REGISTRY: dict[str, type[BaseConnector]] = {}


def register(cls: type[BaseConnector]) -> type[BaseConnector]:
    REGISTRY[cls.slug] = cls
    return cls


def get_connector(
    slug: str, config: dict[str, Any] | None = None, session: httpx.AsyncClient | None = None
) -> BaseConnector:
    cls = REGISTRY.get(slug)
    if cls is None:
        raise KeyError(f"unknown connector slug: {slug}")
    return cls(config=config, session=session)


def get_connector_class(slug: str) -> type[BaseConnector]:
    try:
        return REGISTRY[slug]
    except KeyError as exc:
        raise KeyError(f"unknown connector slug: {slug}") from exc


def all_connectors() -> list[dict[str, Any]]:
    return [
        {"slug": cls.slug, "name": cls.name, "priority": cls.priority, "enabled": cls.enabled}
        for cls in REGISTRY.values()
    ]


def load_all_connectors() -> None:
    import shared.connectors.platforms  # noqa: F401


def _load() -> None:
    import shared.connectors.ashby  # noqa: F401
    import shared.connectors.glassdoor  # noqa: F401
    import shared.connectors.greenhouse  # noqa: F401
    import shared.connectors.html  # noqa: F401
    import shared.connectors.indeed  # noqa: F401
    import shared.connectors.lever  # noqa: F401
    import shared.connectors.linkedin  # noqa: F401
    import shared.connectors.platforms  # noqa: F401
    import shared.connectors.remoteok  # noqa: F401
    import shared.connectors.smartrecruiters  # noqa: F401
    import shared.connectors.weremotely  # noqa: F401
    import shared.connectors.workday  # noqa: F401
    import shared.connectors.zoho  # noqa: F401


_load()
