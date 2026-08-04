from __future__ import annotations

from bs4 import BeautifulSoup

from shared.connectors.base import ConnectorError, RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class WorkdayConnector(HtmlConnector):
    slug: str = "workday"
    name: str = "Workday"
    priority: int = 1

    async def fetch_jobs(self) -> list[RawJob]:
        base = self.config.get("base_url") or self.config.get("url")
        if not base:
            raise ConnectorError("workday: base_url required in config")
        jobs: list[RawJob] = []
        page = 1
        while page <= 5:
            url = f"{base}?locationCountry=&jobFamilyGroup=&page={page}"
            html = (await self._get(url)).text
            page_jobs, has_more = self._parse_html(html, base)
            jobs.extend(page_jobs)
            if not has_more:
                break
            page += 1
        return jobs

    def _parse_html(self, html: str, base: str):
        soup = BeautifulSoup(html, "lxml")
        found: list[RawJob] = []
        rows = soup.select('[data-automation-id="jobPostingLink"], a[href*="job/"]')
        seen: set[str] = set()
        for row in rows:
            href = row.get("href", "")
            if not href or href in seen:
                continue
            seen.add(href)
            url = href if href.startswith("http") else base.rsplit("/", 1)[0] + href
            title = self._clean(row.get_text(" ", strip=True))
            if not title:
                continue
            card = row.find_parent("li") or row.find_parent("div")
            text = card.get_text(" ", strip=True) if card else ""
            parts = text.split(" | ")
            location = ""
            remote = False
            if len(parts) > 1:
                location = self._clean(parts[1])
                remote = any(marker in location.lower() for marker in ("remote", "anywhere"))
            found.append(
                RawJob(
                    source=self.slug,
                    source_id=self._hash_source(url),
                    title=title,
                    location=location,
                    remote=remote,
                    apply_url=url,
                    url=url,
                )
            )
        return found, bool(found)
