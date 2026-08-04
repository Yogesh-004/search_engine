from __future__ import annotations

from typing import Any

from dateutil.parser import parse as parse_date

from shared.connectors.base import ConnectorError, RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class AshbyConnector(HtmlConnector):
    slug: str = "ashby"
    name: str = "Ashby"
    priority: int = 1

    BASE = "https://api.ashbyhq.com/posting-api/job-board/{company}"

    async def fetch_jobs(self) -> list[RawJob]:
        company = self.config.get("company") or self.config.get("slug")
        if not company:
            raise ConnectorError("ashby: company required in config")
        payload = (await self._get(self.BASE.format(company=company))).json()
        data = payload.get("data", []) if isinstance(payload, dict) else []
        jobs: list[RawJob] = []
        for entry in data:
            jobs.append(self._map_entry(entry))
        return jobs

    def _map_entry(self, entry: dict[str, Any]) -> RawJob:
        location_text = self._clean(entry.get("location", ""))
        remote = entry.get("isRemote", False) or any(
            marker in location_text.lower() for marker in ("remote", "anywhere")
        )
        posted_at = None
        if entry.get("publishedAt"):
            try:
                posted_at = parse_date(entry["publishedAt"])
            except (ValueError, OverflowError):
                posted_at = None
        secondary = entry.get("secondaryLocations", [])
        if secondary:
            location_text = f"{location_text}, {', '.join(str(s) for s in secondary)}"
        return RawJob(
            source=self.slug,
            source_id=str(entry.get("jobUrl", entry.get("id", ""))),
            title=self._clean(entry.get("title", "")),
            company=self._clean(
                entry.get("company", {})
                if isinstance(entry.get("company"), str)
                else entry.get("company", {}).get("name", "")
            ),
            location=location_text,
            remote=remote,
            employment_type=self._clean(entry.get("employmentType", "")),
            description=self._clean(
                entry.get("descriptionHtml", entry.get("descriptionPlain", ""))
            ),
            apply_url=self._clean(entry.get("jobUrl", "")),
            posted_at=posted_at,
            raw=entry,
        )
