from __future__ import annotations

import calendar
from datetime import datetime

from shared.connectors.base import RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class WeWorkRemotelyConnector(HtmlConnector):
    slug: str = "weremotely"
    name: str = "WeWorkRemotely"
    priority: int = 2

    FEED = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
    ALL_CATEGORIES = [
        "remote-programming-jobs",
        "remote-design-jobs",
        "remote-devops-sysadmin-jobs",
        "remote-product-jobs",
        "remote-customer-support-jobs",
        "remote-marketing-jobs",
        "remote-sales-jobs",
    ]

    async def fetch_jobs(self) -> list[RawJob]:
        import feedparser

        categories = self.config.get("categories") or self.ALL_CATEGORIES
        jobs: list[RawJob] = []
        for category in categories:
            url = f"https://weworkremotely.com/categories/{category}.rss"
            response = await self._get(url)
            parsed = feedparser.parse(response.content)
            for entry in parsed.entries:
                title = self._clean(entry.get("title", ""))
                link = self._clean(entry.get("link", ""))
                if not title:
                    continue
                company = self._clean(entry.get("company", ""))
                if "-" in title and not company:
                    parts = title.split("-", 1)
                    title, company = parts[0].strip(), parts[1].strip()
                published = getattr(entry, "published_parsed", None) or getattr(
                    entry, "updated_parsed", None
                )
                posted_at = None
                if published:
                    posted_at = datetime.utcfromtimestamp(calendar.timegm(published))
                jobs.append(
                    RawJob(
                        source=self.slug,
                        source_id=self._clean(entry.get("id", link)) or link,
                        title=title,
                        company=company,
                        location="Remote",
                        remote=True,
                        description=self._clean(entry.get("summary", "")),
                        apply_url=link,
                        url=link,
                        posted_at=posted_at,
                    )
                )
        return jobs
