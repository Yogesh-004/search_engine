"""Seed the database with ATS types, job sources, a demo company and a demo user."""

import asyncio
import sys

sys.path.insert(0, "../shared")

from sqlalchemy import select

from shared.connectors.registry import all_connectors
from shared.core.config import get_settings
from shared.core.db import get_session_factory, init_db
from shared.core.logging import setup_logging
from shared.core.security import hash_password
from shared.models import AtsType, CareerPage, Company, JobSource, User, UserPreference, UserProfile

ATS_SEEDS = [
    ("Greenhouse", "greenhouse", "greenhouse"),
    ("Lever", "lever", "lever"),
    ("Ashby", "ashby", "ashby"),
    ("Workday", "workday", "generic_html"),
    ("Oracle Taleo", "taleo", "generic_html"),
    ("SmartRecruiters", "smartrecruiters", "smartrecruiters"),
    ("SAP SuccessFactors", "successfactors", "generic_html"),
    ("BambooHR", "bamboohr", "generic_html"),
    ("Zoho Recruit", "zoho", "generic_html"),
    ("iCIMS", "icims", "generic_html"),
]


async def seed() -> None:
    settings = get_settings()
    logger = setup_logging("seed", settings.log_level)
    await init_db()
    factory = get_session_factory()
    async with factory() as session:
        for name, slug, parser in ATS_SEEDS:
            exists = (
                await session.execute(select(AtsType).where(AtsType.slug == slug))
            ).scalar_one_or_none()
            if exists is None:
                session.add(AtsType(name=name, slug=slug, parser_name=parser))

        for info in all_connectors():
            exists = (
                await session.execute(select(JobSource).where(JobSource.slug == info["slug"]))
            ).scalar_one_or_none()
            if exists is None:
                session.add(
                    JobSource(
                        slug=info["slug"],
                        name=info["name"],
                        connector_type=info["slug"],
                        priority=info["priority"],
                        enabled=info["enabled"],
                    )
                )

        company = (
            await session.execute(select(Company).where(Company.name == "Acme AI"))
        ).scalar_one_or_none()
        if company is None:
            company = Company(
                name="Acme AI",
                domain="acme-ai.io",
                website="https://acme-ai.io",
                career_url="https://boards.greenhouse.io/acmeai",
                industry="artificial intelligence",
                headquarters_location="Remote",
                priority=1,
                discovery_source="manual",
            )
            session.add(company)
            await session.flush()
            session.add(
                CareerPage(
                    company_id=company.id,
                    url=company.career_url,
                    discovery_source="manual",
                    check_interval_seconds=30,
                    last_status="pending",
                )
            )

        user = (
            await session.execute(select(User).where(User.email == "demo@jobintel.ai"))
        ).scalar_one_or_none()
        if user is None:
            user = User(
                email="demo@jobintel.ai",
                password_hash=hash_password("Demo@12345"),
                full_name="Demo Candidate",
            )
            session.add(user)
            await session.flush()
            session.add(
                UserProfile(
                    user_id=user.id,
                    headline="Senior Software Engineer",
                    summary="Backend engineer focused on Python, AI and cloud systems.",
                    skills=["python", "typescript", "aws", "docker", "kubernetes", "fastapi"],
                    locations=["Remote", "Bengaluru"],
                    remote_only=True,
                    salary_min=120000,
                    salary_max=200000,
                    currency="USD",
                    employment_types=["Full-time"],
                    desired_seniority="senior",
                    years_experience=6,
                )
            )
            session.add(
                UserPreference(
                    user_id=user.id,
                    notification_channels=["email", "telegram", "discord"],
                    match_threshold=65,
                )
            )
            logger.info(
                "demo user created", extra={"email": "demo@jobintel.ai", "password": "Demo@12345"}
            )

        await session.commit()
    logger.info("seed complete")


if __name__ == "__main__":
    asyncio.run(seed())
