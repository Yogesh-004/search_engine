from __future__ import annotations

from collections.abc import Callable
from typing import Any

from bs4 import BeautifulSoup

from shared.core.errors import AppError

ParserFn = Callable[[Any, str], dict[str, Any]]

PARSERS: dict[str, ParserFn] = {}


def register_parser(slug: str) -> Callable[[ParserFn], ParserFn]:
    def decorator(fn: ParserFn) -> ParserFn:
        PARSERS[slug] = fn
        return fn

    return decorator


def _text(node: Any) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _detect_remote(location: str) -> bool:
    lowered = location.lower()
    return any(marker in lowered for marker in ("remote", "work from home", "anywhere"))


def _dict_from_json(data: dict[str, Any]) -> dict[str, Any]:
    title = data.get("title") or data.get("name") or data.get("postingTitle") or ""
    location_obj = data.get("location") or {}
    if isinstance(location_obj, dict):
        location = location_obj.get("name") or location_obj.get("city") or ""
    else:
        location = location_obj
    return {
        "title": str(title),
        "location": str(location or ""),
        "remote": data.get("remote") or data.get("isRemote") or _detect_remote(str(location or "")),
        "description": data.get("description") or data.get("content") or data.get("jobAd", ""),
        "apply_url": data.get("applyUrl") or data.get("absolute_url") or data.get("url") or "",
        "posted_at": data.get("postedAt") or data.get("updated_at") or data.get("releasedDate"),
        "skills": data.get("skills") or [],
        "employment_type": data.get("employmentType") or data.get("typeOfEmployment") or "",
        "department": data.get("department") or "",
    }


@register_parser("greenhouse")
def parse_greenhouse(data: Any, url: str) -> dict[str, Any]:
    if isinstance(data, dict):
        return _dict_from_json(data)
    soup = BeautifulSoup(data, "lxml")
    title = soup.select_one("h1") or soup.select_one("[class*='title']")
    location = soup.select_one("[class*='location']")
    return {
        "title": _text(title),
        "location": _text(location),
        "remote": _detect_remote(_text(location)),
        "description": soup.get_text("\n", strip=True),
        "apply_url": url,
    }


@register_parser("lever")
def parse_lever(data: Any, url: str) -> dict[str, Any]:
    if isinstance(data, dict):
        result = _dict_from_json(data)
        result["description"] = _text(BeautifulSoup(data.get("description", ""), "lxml"))
        return result
    soup = BeautifulSoup(data, "lxml")
    title = soup.select_one("h1")
    location = soup.select_one("[class*='location']")
    return {
        "title": _text(title),
        "location": _text(location),
        "remote": _detect_remote(_text(location)),
        "description": soup.get_text("\n", strip=True),
        "apply_url": url,
    }


@register_parser("ashby")
def parse_ashby(data: Any, url: str) -> dict[str, Any]:
    if isinstance(data, dict):
        return _dict_from_json(data)
    return parse_greenhouse(data, url)


@register_parser("smartrecruiters")
def parse_smartrecruiters(data: Any, url: str) -> dict[str, Any]:
    if isinstance(data, dict):
        result = _dict_from_json(data)
        job_ad = data.get("jobAd", {}) or {}
        if "sections" in job_ad:
            section = job_ad["sections"].get("jobDescription", {}) or {}
            result["description"] = section.get("text", "")
        return result
    return parse_greenhouse(data, url)


@register_parser("generic_html")
def parse_generic_html(data: Any, url: str) -> dict[str, Any]:
    if isinstance(data, dict):
        return _dict_from_json(data)
    soup = BeautifulSoup(data, "lxml")
    title = (
        soup.select_one("h1") or soup.select_one("h2[class*='title']") or soup.select_one("title")
    )
    location = soup.select_one("[class*='location']") or soup.select_one("[class*='locat']")
    description = (
        soup.select_one("[class*='description']") or soup.select_one("[class*='jd']") or soup
    )
    return {
        "title": _text(title),
        "location": _text(location),
        "remote": _detect_remote(_text(location)),
        "description": _text(description),
        "apply_url": url,
    }


def create_parser(ats_slug: str | None) -> ParserFn:
    if ats_slug and ats_slug in PARSERS:
        return PARSERS[ats_slug]
    return PARSERS["generic_html"]


def parse(ats_slug: str | None, data: Any, url: str = "") -> dict[str, Any]:
    parser = create_parser(ats_slug)
    try:
        result = parser(data, url)
    except Exception as exc:
        raise AppError(
            f"parser {ats_slug or 'generic_html'} failed: {exc}", 422, "parse_error"
        ) from exc
    if not result.get("title"):
        result["title"] = "Unknown position"
    return result
