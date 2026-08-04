from __future__ import annotations

from typing import Any

from shared.connectors.base import ConnectorError, RawJob
from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


@register
class ZohoRecruitConnector(HtmlConnector):
    slug: str = "zoho"
    name: str = "Zoho Recruit"
    priority: int = 2

    TOKEN_URL = "https://accounts.zoho.{domain}/oauth/v2/token"
    JOBS_URL = "https://recruit.zoho.{domain}/recruit/v2/Jobs"

    async def fetch_jobs(self) -> list[RawJob]:
        client_id = self.config.get("client_id")
        client_secret = self.config.get("client_secret")
        refresh_token = self.config.get("refresh_token")
        domain = self.config.get("domain", "com")
        if not (client_id and client_secret and refresh_token):
            raise ConnectorError("zoho: client_id, client_secret, refresh_token required")
        access = await self._access_token(client_id, client_secret, refresh_token, domain)
        headers = {"Authorization": f"Zoho-oauthtoken {access}"}
        params: dict[str, Any] = {"page": 1, "per_page": 200}
        jobs: list[RawJob] = []
        while True:
            data = (
                await self._get(self.JOBS_URL.format(domain=domain), params=params, headers=headers)
            ).json()
            records = data.get("data", [])
            for record in records:
                job = self._map_entry(record)
                if job is not None:
                    jobs.append(job)
            info = data.get("info", {})
            if info.get("more_records", False):
                params["page"] = int(info.get("page", 1)) + 1
            else:
                break
        return jobs

    async def _access_token(
        self, client_id: str, client_secret: str, refresh_token: str, domain: str
    ) -> str:
        payload = await self._post(
            self.TOKEN_URL.format(domain=domain),
            json_body={
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
                "grant_type": "refresh_token",
            },
        )
        data = payload.json()
        token = data.get("access_token")
        if not token:
            raise ConnectorError("zoho: failed to obtain access token")
        return token

    def _map_entry(self, record: dict[str, Any]) -> RawJob:
        if not record.get("Posting_Title"):
            return None
        salary_text = self._clean(record.get("Salary", ""))
        return RawJob(
            source=self.slug,
            source_id=str(record.get("Job_ID", "")),
            title=self._clean(record.get("Posting_Title", "")),
            company=self._clean(record.get("Company_Name", "")),
            location=self._clean(record.get("Work_Location", "")),
            employment_type=self._clean(record.get("Employment_Type", "")),
            salary_raw_text=salary_text,
            description=self._clean(record.get("Job_Description", "")),
            apply_url=self._clean(record.get("Permalink", "")),
            posted_at=None,
            raw=record,
        )
