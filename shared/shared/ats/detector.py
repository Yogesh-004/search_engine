from __future__ import annotations

import httpx

from shared.core.retry import async_retry

FINGERPRINTS: dict[str, dict[str, object]] = {
    "greenhouse": {
        "name": "Greenhouse",
        "url_markers": ["boards.greenhouse.io", "boards-api.greenhouse.io", "greenhouse.io"],
        "html_markers": ["greenhouse_jobs_app", "data-company-slug"],
    },
    "lever": {
        "name": "Lever",
        "url_markers": ["jobs.lever.co", "api.lever.co"],
        "html_markers": ["lever-jobs", "data-lever"],
    },
    "ashby": {
        "name": "Ashby",
        "url_markers": ["ashbyhq.com", "jobs.ashbyhq.com"],
        "html_markers": ["ashby_jobs"],
    },
    "workday": {
        "name": "Workday",
        "url_markers": ["myworkdayjobs.com", "wd1.myworkdayjobs.com", "workdayjobs.com"],
        "html_markers": ["workday", "jobPostingLink"],
    },
    "taleo": {
        "name": "Oracle Taleo",
        "url_markers": ["taleo.net", "taleo.jobs"],
        "html_markers": ["taleo"],
    },
    "smartrecruiters": {
        "name": "SmartRecruiters",
        "url_markers": ["smartrecruiters.com", "jobs.smartrecruiters.com"],
        "html_markers": ["smartrecruiters"],
    },
    "successfactors": {
        "name": "SAP SuccessFactors",
        "url_markers": ["successfactors", "jobs.sap.com", "careers.sap.com"],
        "html_markers": ["successfactors", "sf-job-search"],
    },
    "bamboohr": {
        "name": "BambooHR",
        "url_markers": ["bamboohr.com/careers", "jobs.bamboohr.com"],
        "html_markers": ["bamboohr"],
    },
    "zoho": {
        "name": "Zoho Recruit",
        "url_markers": ["zohorecruit.com", "zoho.com"],
        "html_markers": ["zohorecruit", "zohorecruitjobs"],
    },
    "icims": {
        "name": "iCIMS",
        "url_markers": ["icims.com/jobs", "careers.icims.com"],
        "html_markers": ["icims"],
    },
}


def detect_from_url(url: str) -> str | None:
    lowered = url.lower()
    for slug, fp in FINGERPRINTS.items():
        for marker in fp["url_markers"]:
            if marker in lowered:
                return slug
    return None


def detect_from_html(html: str) -> str | None:
    lowered = html.lower()
    for slug, fp in FINGERPRINTS.items():
        for marker in fp["html_markers"]:
            if marker in lowered:
                return slug
    return None


def detect(url: str, html: str = "") -> str | None:
    return detect_from_url(url) or detect_from_html(html)


@async_retry(attempts=3, base=1.0, exceptions=(httpx.HTTPError,))
async def probe(url: str) -> tuple[str, str | None]:
    async with httpx.AsyncClient(
        timeout=20.0,
        headers={"User-Agent": "JobIntelBot/1.0"},
        follow_redirects=True,
    ) as client:
        response = await client.get(url)
        return response.url.string, detect(response.url.string, response.text[:200_000])
