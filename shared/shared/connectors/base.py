from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

from shared.core.retry import async_retry


@dataclass
class RawJob:
    source: str
    source_id: str
    title: str
    company: str = ""
    location: str = ""
    remote: bool = False
    salary_min: float | None = None
    salary_max: float | None = None
    currency: str = ""
    salary_raw_text: str = ""
    experience_min: float | None = None
    experience_max: float | None = None
    skills: list[str] = field(default_factory=list)
    department: str = ""
    employment_type: str = ""
    description: str = ""
    apply_url: str = ""
    recruiter: str = ""
    posted_at: datetime | None = None
    benefits: list[str] = field(default_factory=list)
    visa_sponsorship: bool = False
    relocation: bool = False
    url: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


class ConnectorError(Exception):
    pass


class BaseConnector(ABC):
    slug: str = "base"
    name: str = "Base Connector"
    priority: int = 4
    enabled: bool = True

    def __init__(
        self, config: dict[str, Any] | None = None, session: httpx.AsyncClient | None = None
    ):
        self.config: dict[str, Any] = config or {}
        self.logger = logging.getLogger(f"connector.{self.slug}")
        self._session = session
        self._owns_session = session is None

    @abstractmethod
    async def fetch_jobs(self) -> list[RawJob]:
        pass

    def _client(self) -> httpx.AsyncClient:
        if self._session is None:
            self._session = httpx.AsyncClient(
                timeout=30.0,
                headers={"User-Agent": "JobIntelBot/1.0 (+https://jobintel.ai)"},
                follow_redirects=True,
            )
        return self._session

    async def close(self) -> None:
        if self._owns_session and self._session is not None:
            await self._session.aclose()
            self._session = None

    @async_retry(attempts=4, base=1.5, exceptions=(httpx.HTTPError,))
    async def _get(
        self, url: str, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None
    ) -> httpx.Response:
        response = await self._client().get(url, params=params, headers=headers)
        response.raise_for_status()
        return response

    @async_retry(attempts=3, base=1.0, exceptions=(httpx.HTTPError,))
    async def _post(
        self,
        url: str,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        response = await self._client().post(url, json=json_body, headers=headers)
        response.raise_for_status()
        return response

    @staticmethod
    def _clean(value: Any) -> str:
        if value is None:
            return ""
        return " ".join(str(value).split())

    @staticmethod
    def _int(value: Any) -> int | None:
        try:
            return int(float(str(value).replace(",", "").strip()))
        except (TypeError, ValueError):
            return None
