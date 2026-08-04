from __future__ import annotations

from typing import Any

from dateutil.parser import parse as parse_date

from shared.connectors.base import ConnectorError, RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class RemoteOKConnector(HtmlConnector):
    slug: str = "remoteok"
    name: str = "RemoteOK"
    priority: int = 2

    BASE = "https://remoteok.com/api"

    async def fetch_jobs(self) -> list[RawJob]:
        payload = (await self._get(self.BASE)).json()
        if not isinstance(payload, list):
            raise ConnectorError("remoteok: unexpected payload")
        jobs: list[RawJob] = []
        for entry in payload[1:]:
            job = self._map_entry(entry)
            if job is not None:
                jobs.append(job)
        return jobs

    def _map_entry(self, entry: dict[str, Any]) -> RawJob:
        title = self._clean(entry.get("position", entry.get("title", "")))
        if not title:
            return None
        posted_at = None
        if entry.get("date"):
            try:
                posted_at = parse_date(entry["date"])
            except (ValueError, OverflowError):
                posted_at = None
        tags = [self._clean(t) for t in (entry.get("tags") or [])]
        salary_text = self._clean(entry.get("salary", ""))
        return RawJob(
            source=self.slug,
            source_id=str(entry.get("id", "")),
            title=self._clean(entry.get("position", entry.get("title", ""))),
            company=self._clean(entry.get("company", "")),
            location=self._clean(entry.get("location", "Remote")),
            remote=True,
            salary_raw_text=salary_text,
            skills=tags,
            description=self._clean(entry.get("description", "")),
            apply_url=self._clean(entry.get("url", "")),
            posted_at=posted_at,
            raw=entry,
        )
