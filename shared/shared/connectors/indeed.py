from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from shared.connectors.base import RawJob
from shared.connectors.registry import register
from shared.connectors.scraper import PlaywrightConnector


@register
class IndeedConnector(PlaywrightConnector):
    slug: str = "indeed"
    name: str = "Indeed"
    priority: int = 1

    DEFAULT_URL = "https://in.indeed.com/jobs?q=software+engineer&l=&fromage=7"

    def __init__(self, config: dict[str, Any] = None, session=None):
        super().__init__(config, session)
        self.jobs_url = self.config.get("jobs_url") or self.DEFAULT_URL

    async def fetch_jobs(self) -> list[RawJob]:
        html = await self._fetch_page()
        soup = BeautifulSoup(html, "lxml")
        jobs: list[RawJob] = []
        for card in soup.select("li[data-testid='job-listing'], .job_seen_beacon, div[data-jk]"):
            link = card.select_one("a[data-jk], h2 a, a.jcs-JobTitle")
            if not link:
                continue
            url = self._clean(link.get("href", ""))
            if url.startswith("/"):
                url = "https://in.indeed.com" + url
            title = self._clean(link.get_text(" ", strip=True))
            company_node = card.select_one(
                '[data-testid="company-name"], .companyName, .company_location'
            )
            location_node = card.select_one('[data-testid="text-location"], .companyLocation')
            if not title:
                continue
            location = self._clean(location_node.get_text(" ", strip=True)) if location_node else ""
            remote = any(
                marker in (title + " " + location).lower()
                for marker in ("remote", "work from home")
            )
            company = self._clean(company_node.get_text(" ", strip=True)) if company_node else ""
            if company and company.startswith("Remote"):
                parts = company.split(" ", 1)
                if len(parts) > 1:
                    company = parts[1]
            jobs.append(
                RawJob(
                    source=self.slug,
                    source_id=self._hash_source(url),
                    title=title,
                    company=company,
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
