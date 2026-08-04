from __future__ import annotations

from typing import Any

from shared.connectors.base import BaseConnector, ConnectorError, RawJob
from shared.connectors.registry import register


class PlaywrightScraper:
    def __init__(self, headless: bool = True, extra_headers: dict[str, str] | None = None):
        self.headless = headless
        self.extra_headers = extra_headers or {}
        self._playwright = None
        self._browser = None

    async def start(self) -> None:
        if self._browser is not None:
            return
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise ConnectorError(
                "playwright not installed (pip install jobintel-shared[scrape])"
            ) from exc
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)

    async def fetch(self, url: str, wait_selector: str = "", wait_ms: int = 2000) -> str:
        await self.start()
        page = await self._browser.new_page()
        try:
            if self.extra_headers:
                await page.set_extra_http_headers(self.extra_headers)
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(wait_ms)
            if wait_selector:
                try:
                    await page.wait_for_selector(wait_selector, timeout=10000)
                except Exception:
                    pass
            return await page.content()
        finally:
            await page.close()

    async def close(self) -> None:
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._browser = None
        self._playwright = None


@register
class PlaywrightConnector(BaseConnector):
    slug: str = "playwright"
    name: str = "Generic Playwright Connector"

    jobs_url: str = ""
    headless: bool = True

    def __init__(self, config: dict[str, Any] | None = None, session=None):
        super().__init__(config, session)
        self.jobs_url = self.config.get("jobs_url") or self.jobs_url
        self._scraper = PlaywrightScraper(headless=self.config.get("headless", self.headless))

    async def _fetch_page(self) -> str:
        if not self.jobs_url:
            raise ConnectorError(f"{self.slug}: jobs_url not configured")
        return await self._scraper.fetch(self.jobs_url)

    async def fetch_jobs(self) -> list[RawJob]:
        html = await self._fetch_page()
        return self._parse_html(html)

    def _parse_html(self, html: str) -> list[RawJob]:
        return []

    async def close(self) -> None:
        await self._scraper.close()
        await super().close()
