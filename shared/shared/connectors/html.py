from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup
from dateutil.parser import parse as parse_date

from shared.connectors.base import BaseConnector, ConnectorError, RawJob
from shared.connectors.registry import register

REMOTE_MARKERS = ("remote", "work from home", "fully remote", "work from anywhere")


@register
class HtmlConnector(BaseConnector):
    slug: str = "html"
    name: str = "Generic HTML Connector"

    jobs_url: str = ""
    list_selector: str = ""
    item_mapping: dict[str, str] = {}

    def __init__(self, config: dict[str, Any] | None = None, session=None):
        super().__init__(config, session)
        self.jobs_url = self.config.get("jobs_url") or self.jobs_url
        self.list_selector = self.config.get("list_selector") or self.list_selector
        self.item_mapping = self.config.get("item_mapping") or self.item_mapping

    async def fetch_jobs(self) -> list[RawJob]:
        if not self.jobs_url:
            raise ConnectorError(f"{self.slug}: jobs_url not configured")
        html = (await self._get(self.jobs_url)).text
        return self._parse_html(html)

    def _parse_html(self, html: str) -> list[RawJob]:
        soup = BeautifulSoup(html, "lxml")
        nodes = soup.select(self.list_selector) if self.list_selector else [soup]
        jobs: list[RawJob] = []
        for idx, node in enumerate(nodes):
            item = self._extract_item(node, idx)
            if item and item["title"]:
                source_id = item.pop("source_id")
                title = item.pop("title")
                jobs.append(RawJob(source=self.slug, source_id=source_id, title=title, **item))
        return jobs

    def _extract_item(self, node: Any, idx: int) -> dict[str, Any] | None:
        data: dict[str, Any] = {}
        for field_name, selector in self.item_mapping.items():
            selected = node.select_one(selector)
            if selected is not None:
                data[field_name] = self._clean(selected.get_text(" ", strip=True))
        if not data.get("title"):
            return None
        data["source_id"] = str(self._hash_source(data.get("title", "") + str(idx)))
        data["description"] = data.get("description", data.get("title", ""))
        data["apply_url"] = data.get("apply_url", self.jobs_url)
        location = data.get("location", "")
        data["remote"] = any(marker in location.lower() for marker in REMOTE_MARKERS)
        if "posted_at" in data and data["posted_at"]:
            try:
                data["posted_at"] = parse_date(data["posted_at"])
            except (ValueError, OverflowError):
                data["posted_at"] = None
        return data

    def _hash_source(self, value: str) -> str:
        import hashlib

        return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]
