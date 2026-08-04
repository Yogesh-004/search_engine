from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from shared.core.config import Settings
from shared.core.logging import get_logger

logger = get_logger("company.discovery")


@dataclass
class CompanyCandidate:
    name: str
    domain: str = ""
    website: str = ""
    career_url: str = ""
    industry: str = ""
    headquarters_location: str = ""
    size_range: str = ""
    funding: dict[str, Any] = None
    priority: int = 3
    source: str = ""


class DiscoverySource(ABC):
    slug: str = "base"
    name: str = "Base"

    def __init__(self, settings: Settings):
        self.settings = settings

    @abstractmethod
    async def discover(self, limit: int) -> list[CompanyCandidate]:
        pass


class YCombinatorSource(DiscoverySource):
    slug = "yc"
    name = "Y Combinator"
    URL = "https://www.ycombinator.com/companies.json"

    async def discover(self, limit: int) -> list[CompanyCandidate]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(self.URL)
            response.raise_for_status()
        companies = response.json()[:limit]
        results: list[CompanyCandidate] = []
        for entry in companies:
            name = entry.get("name", "").strip()
            if not name:
                continue
            website = (entry.get("website") or "").strip()
            domain = website.replace("https://", "").replace("http://", "").split("/")[0]
            results.append(
                CompanyCandidate(
                    name=name,
                    domain=domain,
                    website=website,
                    career_url=(
                        entry.get("company_url") or f"{website}/careers" if website else ""
                    ).strip(),
                    industry=", ".join(entry.get("tags", [])[:3]),
                    headquarters_location=entry.get("location", ""),
                    size_range=entry.get("team_size", ""),
                    funding={
                        "stage": entry.get("growth_stage", ""),
                        "total_raised": entry.get("total_raised", ""),
                    },
                    priority=2,
                    source=self.slug,
                )
            )
        return results


class CrunchbaseSource(DiscoverySource):
    slug = "crunchbase"
    name = "Crunchbase"
    URL = "https://api.crunchbase.com/api/v4/entities/organizations/search"

    async def discover(self, limit: int) -> list[CompanyCandidate]:
        if not self.settings.crunchbase_api_key:
            logger.info("crunchbase api key missing, skipping discovery")
            return []
        body = {
            "query": [{"type": "predicate", "field": "website_url", "operator": "is_present"}],
            "limit": min(limit, 100),
        }
        headers = {"X-cb-user-key": self.settings.crunchbase_api_key}
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(self.URL, json=body, headers=headers)
            response.raise_for_status()
        data = response.json()
        results: list[CompanyCandidate] = []
        for entity in data.get("entities", []):
            props = entity.get("properties", {})
            name = props.get("name", "").strip()
            website = (props.get("website_url") or props.get("homepage_url") or "").strip()
            if not name or not website:
                continue
            domain = website.replace("https://", "").replace("http://", "").split("/")[0]
            results.append(
                CompanyCandidate(
                    name=name,
                    domain=domain,
                    website=website,
                    career_url=f"{website}/careers",
                    industry=props.get("categories", [""])[0] if props.get("categories") else "",
                    headquarters_location=props.get("location_identifiers", [{}])[0].get(
                        "value", ""
                    )
                    if props.get("location_identifiers")
                    else "",
                    size_range=props.get("num_employees_enum", ""),
                    funding={"total_raised": props.get("total_funding_usd", "")},
                    priority=3,
                    source=self.slug,
                )
            )
        return results


class GitHubSource(DiscoverySource):
    slug = "github"
    name = "GitHub Organizations"
    URL = "https://api.github.com/search/organizations"

    async def discover(self, limit: int) -> list[CompanyCandidate]:
        headers = {"Accept": "application/vnd.github+json"}
        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token}"
        params = {
            "q": "type:org",
            "sort": "repositories",
            "order": "desc",
            "per_page": min(limit, 30),
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(self.URL, params=params, headers=headers)
            if response.status_code in (403, 401):
                logger.info("github api rate limited or unauthorized")
                return []
            response.raise_for_status()
        results: list[CompanyCandidate] = []
        for item in response.json().get("items", []):
            name = item.get("login", "").strip()
            blog = (item.get("blog") or "").strip()
            website = blog if blog.startswith("http") else f"https://{name}.com"
            domain = website.replace("https://", "").replace("http://", "").split("/")[0]
            results.append(
                CompanyCandidate(
                    name=name.title(),
                    domain=domain,
                    website=website,
                    career_url=f"{website}/careers",
                    industry="technology",
                    priority=3,
                    source=self.slug,
                )
            )
        return results


class ProductHuntSource(DiscoverySource):
    slug = "producthunt"
    name = "Product Hunt"
    URL = "https://api.producthunt.com/v2/api/graphql"

    async def discover(self, limit: int) -> list[CompanyCandidate]:
        if not self.settings.producthunt_token:
            logger.info("producthunt token missing, skipping discovery")
            return []
        query = """
        query { posts(first: 20, order: VOTES) { edges { node {
          name, tagline, website, url
        } } } }
        """
        headers = {
            "Authorization": f"Bearer {self.settings.producthunt_token}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(self.URL, json={"query": query}, headers=headers)
            response.raise_for_status()
        data = response.json()
        results: list[CompanyCandidate] = []
        for edge in data.get("data", {}).get("posts", {}).get("edges", []):
            node = edge.get("node", {})
            name = node.get("name", "").strip()
            website = (node.get("website") or "").strip()
            if not name or not website:
                continue
            domain = website.replace("https://", "").replace("http://", "").split("/")[0]
            results.append(
                CompanyCandidate(
                    name=name,
                    domain=domain,
                    website=website,
                    career_url=f"{website}/careers",
                    industry="startup",
                    priority=2,
                    source=self.slug,
                )
            )
        return results[:limit]


SOURCES: dict[str, Any] = {
    "yc": YCombinatorSource,
    "crunchbase": CrunchbaseSource,
    "github": GitHubSource,
    "producthunt": ProductHuntSource,
}


async def discover_companies(
    settings: Settings, sources: list[str] | None = None, limit: int = 50
) -> list[CompanyCandidate]:
    selected = sources or list(SOURCES.keys())
    results: list[CompanyCandidate] = []
    for slug in selected:
        cls = SOURCES.get(slug)
        if cls is None:
            continue
        try:
            source = cls(settings)
            results.extend(await source.discover(limit))
        except Exception as exc:
            logger.error("discovery source failed", extra={"source": slug, "error": str(exc)})
    return results
