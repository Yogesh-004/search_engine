from __future__ import annotations

from typing import Any

from dateutil.parser import parse as parse_date

from shared.connectors.base import ConnectorError, RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class LeverConnector(HtmlConnector):
    slug: str = "lever"
    name: str = "Lever"
    priority: int = 1

    BASE = "https://api.lever.co/v0/postings/{company}?mode=json"

    async def fetch_jobs(self) -> list[RawJob]:
        company = self.config.get("company") or self.config.get("slug")
        if not company:
            raise ConnectorError("lever: company required in config")
        payload = (await self._get(self.BASE.format(company=company))).json()
        if not isinstance(payload, list):
            raise ConnectorError(f"lever: unexpected payload for {company}")
        jobs: list[RawJob] = []
        for entry in payload:
            jobs.append(self._map_entry(entry))
        return jobs

    def _map_entry(self, entry: dict[str, Any]) -> RawJob:
        location = self._clean(entry.get("location", ""))
        remote = any(marker in location.lower() for marker in ("remote", "anywhere", "wfh"))
        posted_at = None
        if entry.get("createdAt"):
            try:
                posted_at = parse_date(entry["createdAt"])
            except (ValueError, OverflowError):
                posted_at = None
        description_html = entry.get("description", "") or ""
        list_html = entry.get("lists", [])
        text_parts = [description_html]
        for block in list_html:
            text_parts.append(self._clean(block.get("content", "")))
        salary_text = self._clean(entry.get("salaryRange", {}).get("summary", ""))
        return RawJob(
            source=self.slug,
            source_id=str(entry.get("id", "")),
            title=self._clean(entry.get("text", "")),
            company=self._clean(entry.get("companyName", "")),
            location=location,
            remote=remote,
            salary_raw_text=salary_text,
            department=self._clean(entry.get("categories", {}).get("team", "")),
            employment_type=self._clean(entry.get("categories", {}).get("commitment", "")),
            description="\n".join(text_parts),
            apply_url=self._clean(entry.get("hostedUrl", "")),
            posted_at=posted_at,
            raw=entry,
        )
