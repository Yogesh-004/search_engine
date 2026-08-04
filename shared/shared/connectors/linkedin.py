from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from shared.connectors.base import RawJob
from shared.connectors.registry import register
from shared.connectors.scraper import PlaywrightConnector


@register
class LinkedInConnector(PlaywrightConnector):
    slug: str = "linkedin"
    name: str = "LinkedIn"
    priority: int = 1

    DEFAULT_URL = (
        "https://www.linkedin.com/jobs/search?keywords=software%20engineer&f_WT=2&refresh=true"
    )

    def __init__(self, config: dict[str, Any] = None, session=None):
        super().__init__(config, session)
        self.jobs_url = self.config.get("jobs_url") or self.DEFAULT_URL

    async def fetch_jobs(self) -> list[RawJob]:
        html = await self._fetch_page()
        soup = BeautifulSoup(html, "lxml")
        jobs: list[RawJob] = []
        for card in soup.select("li[data-occludable-job-id], .base-card"):
            link = card.select_one("a.base-card__full-link, a[href*='/jobs/view/']")
            if not link:
                continue
            url = self._clean(link.get("href", ""))
            title_node = card.select_one(".base-search-card__title, h3")
            company_node = card.select_one(".base-search-card__subtitle, h4")
            location_node = card.select_one(
                ".job-search-card__location, .base-search-card__metadata"
            )
            if not title_node:
                continue
            location = self._clean(location_node.get_text(" ", strip=True)) if location_node else ""
            remote = any(marker in location.lower() for marker in ("remote", "anywhere"))
            jobs.append(
                RawJob(
                    source=self.slug,
                    source_id=self._hash_source(url),
                    title=self._clean(title_node.get_text(" ", strip=True)),
                    company=self._clean(company_node.get_text(" ", strip=True))
                    if company_node
                    else "",
                    location=location,
                    remote=remote,
                    apply_url=url,
                    url=url,
                )
            )
        return jobs

    def _hash_source(self, value: str) -> str:
        import hashlib

        return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]

    def _parse_html(self, html: str) -> list[RawJob]:
        return []
