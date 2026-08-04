from __future__ import annotations

import calendar
from datetime import datetime
from typing import Any

import feedparser

from shared.connectors.base import BaseConnector, ConnectorError, RawJob
from shared.connectors.registry import register

REMOTE_MARKERS = ("remote", "work from home", "work from anywhere")


@register
class RssConnector(BaseConnector):
    slug: str = "rss"
    name: str = "Generic RSS Connector"

    feeds: list[str] = []
    location_field: str = "location"

    def __init__(self, config: dict[str, Any] | None = None, session=None):
        super().__init__(config, session)
        self.feeds = self.config.get("feeds") or self.feeds

    async def fetch_jobs(self) -> list[RawJob]:
        if not self.feeds:
            raise ConnectorError(f"{self.slug}: no feeds configured")
        jobs: list[RawJob] = []
        for feed_url in self.feeds:
            response = await self._get(feed_url)
            parsed = feedparser.parse(response.content)
            for entry in parsed.entries:
                jobs.append(self._entry_to_job(entry))
        return jobs

    def _entry_to_job(self, entry: Any) -> RawJob:
        title = self._clean(getattr(entry, "title", ""))
        link = self._clean(getattr(entry, "link", ""))
        summary_html = self._clean(
            getattr(entry, "summary", "") or getattr(entry, "description", "")
        )
        company = ""
        location = ""
        if "-" in title:
            parts = title.split("-", 1)
            title, company = parts[0].strip(), parts[1].strip()
        location = self._clean(entry.get(self.location_field, "")) if hasattr(entry, "get") else ""
        remote = any(marker in (title + " " + location).lower() for marker in REMOTE_MARKERS)
        published = getattr(entry, "published_parsed", None) or getattr(
            entry, "updated_parsed", None
        )
        posted_at = None
        if published:
            posted_at = datetime.utcfromtimestamp(calendar.timegm(published))
        return RawJob(
            source=self.slug,
            source_id=self._clean(getattr(entry, "id", link)) or link,
            title=title,
            company=company,
            location=location,
            remote=remote,
            description=summary_html,
            apply_url=link,
            url=link,
            posted_at=posted_at,
        )
