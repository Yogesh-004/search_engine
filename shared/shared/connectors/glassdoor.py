from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from shared.connectors.base import RawJob
from shared.connectors.registry import register
from shared.connectors.scraper import PlaywrightConnector


@register
class GlassdoorConnector(PlaywrightConnector):
    slug: str = "glassdoor"
    name: str = "Glassdoor"
    priority: int = 1

    DEFAULT_URL = "https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword=software%20engineer"

    def __init__(self, config: dict[str, Any] = None, session=None):
        super().__init__(config, session)
        self.jobs_url = self.config.get("jobs_url") or self.DEFAULT_URL

    async def fetch_jobs(self) -> list[RawJob]:
        html = await self._fetch_page()
        soup = BeautifulSoup(html, "lxml")
        jobs: list[RawJob] = []
        for card in soup.select("li.react-job-listing, div[data-job-id], article"):
            link = card.select_one("a[href*='/job-listing/'], a[href*='job-listing.htm']")
            if not link:
                continue
            url = self._clean(link.get("href", ""))
            if url.startswith("/"):
                url = "https://www.glassdoor.co.in" + url
            title = self._clean(link.get_text(" ", strip=True))
            if not title:
                continue
            company_node = card.select_one(
                "div[data-test='employer-name'], span.employer-name, div.employer-name"
            )
            location_node = card.select_one("div[data-test='job-location'], span.location")
            location = self._clean(location_node.get_text(" ", strip=True)) if location_node else ""
            jobs.append(
                RawJob(
                    source=self.slug,
                    source_id=self._hash_source(url),
                    title=title,
                    company=self._clean(company_node.get_text(" ", strip=True))
                    if company_node
                    else "",
                    location=location,
                    remote=any(marker in location.lower() for marker in ("remote", "anywhere")),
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
