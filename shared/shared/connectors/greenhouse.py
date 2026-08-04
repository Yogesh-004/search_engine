from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup
from dateutil.parser import parse as parse_date

from shared.connectors.base import ConnectorError, RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class GreenhouseConnector(HtmlConnector):
    slug: str = "greenhouse"
    name: str = "Greenhouse"
    priority: int = 1

    BASE = "https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs"

    async def fetch_jobs(self) -> list[RawJob]:
        board_token = self.config.get("board_token") or self.config.get("token")
        company = self.config.get("company") or self.config.get("organization")
        if not board_token and company:
            board_token = company
        if not board_token:
            raise ConnectorError("greenhouse: board_token/company required in config")
        data = (await self._get(self.BASE.format(board_token=board_token))).json()
        jobs: list[RawJob] = []
        for entry in data.get("jobs", []):
            job = self._map_entry(entry)
            if job is not None:
                jobs.append(job)
        return jobs

    def _map_entry(self, entry: dict[str, Any]) -> RawJob:
        content_html = entry.get("content", "")
        soup = BeautifulSoup(content_html, "lxml")
        location = self._clean(entry.get("location", {}).get("name", ""))
        remote = any(
            marker in location.lower() for marker in ("remote", "work from home", "anywhere")
        )
        posted_at = None
        if entry.get("updated_at"):
            try:
                posted_at = parse_date(entry["updated_at"])
            except (ValueError, OverflowError):
                posted_at = None
        description = soup.get_text("\n", strip=True) if soup else ""
        return RawJob(
            source=self.slug,
            source_id=str(entry.get("id", "")),
            title=self._clean(entry.get("title", "")),
            company=self._clean(entry.get("company_name", "")),
            location=location,
            remote=remote,
            department=self._clean(entry.get("department", "")),
            description=description,
            apply_url=self._clean(entry.get("absolute_url", "")),
            posted_at=posted_at,
            raw=entry,
        )
