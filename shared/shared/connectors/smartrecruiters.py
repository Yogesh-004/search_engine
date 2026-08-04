from __future__ import annotations

from typing import Any

from dateutil.parser import parse as parse_date

from shared.connectors.base import ConnectorError, RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class SmartRecruitersConnector(HtmlConnector):
    slug: str = "smartrecruiters"
    name: str = "SmartRecruiters"
    priority: int = 1

    BASE = "https://api.smartrecruiters.com/v1/companies/{company}/postings"

    async def fetch_jobs(self) -> list[RawJob]:
        company = self.config.get("company") or self.config.get("slug")
        if not company:
            raise ConnectorError("smartrecruiters: company required in config")
        params = {"limit": 100, "offset": 0}
        jobs: list[RawJob] = []
        while True:
            data = (await self._get(self.BASE.format(company=company), params=params)).json()
            content = data.get("content", [])
            for entry in content:
                job = self._map_entry(entry)
                if job is not None:
                    jobs.append(job)
            total = data.get("totalFound", 0)
            params["offset"] += len(content)
            if params["offset"] >= total or not content:
                break
        return jobs

    def _map_entry(self, entry: dict[str, Any]) -> RawJob:
        location = entry.get("location", {}) or {}
        loc_text = " / ".join(str(location.get(k, "") or "") for k in ("city", "region", "country"))
        loc_text = self._clean(loc_text)
        remote = entry.get("workplace", "") == "REMOTE" or any(
            marker in loc_text.lower() for marker in ("remote", "anywhere")
        )
        posted_at = None
        if entry.get("releasedDate"):
            try:
                posted_at = parse_date(entry["releasedDate"])
            except (ValueError, OverflowError):
                posted_at = None
        job_ad = entry.get("jobAd", {}) or {}
        salary = job_ad.get("salary", {}) or {}
        salary_min = self._int(salary.get("min") or salary.get("minimal"))
        salary_max = self._int(salary.get("max") or salary.get("maximal"))
        currency = self._clean(salary.get("currency", ""))
        skills = [s.get("skill", "") for s in (job_ad.get("skills", []) or [])]
        return RawJob(
            source=self.slug,
            source_id=str(entry.get("refNumber", "")),
            title=self._clean(entry.get("name", "")),
            company=self._clean(
                entry.get("company", {}).get("name", "")
                if isinstance(entry.get("company"), dict)
                else ""
            ),
            location=loc_text,
            remote=remote,
            salary_min=salary_min,
            salary_max=salary_max,
            currency=currency,
            skills=skills,
            department=self._clean(job_ad.get("department", "")),
            employment_type=self._clean(entry.get("typeOfEmployment", "")),
            description=self._clean(
                job_ad.get("sections", {}).get("jobDescription", {}).get("text", "")
            ),
            apply_url=self._clean(entry.get("applyUrl", "")),
            posted_at=posted_at,
            raw=entry,
        )
