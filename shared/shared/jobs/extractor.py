from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime

from shared.connectors.base import RawJob

SKILL_KEYWORDS = [
    "python",
    "java",
    "javascript",
    "typescript",
    "go",
    "golang",
    "rust",
    "c++",
    "c#",
    "ruby",
    "php",
    "swift",
    "kotlin",
    "scala",
    "r",
    "sql",
    "mysql",
    "postgresql",
    "postgres",
    "mongodb",
    "redis",
    "cassandra",
    "elasticsearch",
    "kafka",
    "spark",
    "hadoop",
    "docker",
    "kubernetes",
    "k8s",
    "aws",
    "azure",
    "gcp",
    "google cloud",
    "terraform",
    "ansible",
    "jenkins",
    "git",
    "github",
    "gitlab",
    "ci/cd",
    "react",
    "react.js",
    "react native",
    "angular",
    "vue",
    "vue.js",
    "svelte",
    "next.js",
    "node.js",
    "express",
    "django",
    "flask",
    "fastapi",
    "spring",
    "spring boot",
    "laravel",
    "rails",
    "graphql",
    "rest api",
    "grpc",
    "microservices",
    "machine learning",
    "ml",
    "deep learning",
    "nlp",
    "tensorflow",
    "pytorch",
    "opencv",
    "llm",
    "gpt",
    "rag",
    "data science",
    "data engineering",
    "etl",
    "tableau",
    "power bi",
    "snowflake",
    "bigquery",
    "dbt",
    "airflow",
    "linux",
    "unix",
    "bash",
    "shell",
    "networking",
    "cybersecurity",
    "security",
    "devsecops",
    "sre",
    "agile",
    "scrum",
    "jira",
    "figma",
    "excel",
    "product management",
    "project management",
]

REMOTE_MARKERS = ("remote", "work from home", "work from anywhere", "fully remote", "hybrid")
VISA_MARKERS = ("visa sponsorship", "visa sponsored", "sponsors visas", "h1b", "h1-b", "work visa")
RELOCATION_MARKERS = ("relocation", "relocation assistance", "relocate", "relocation support")
SENIOR_MARKERS = {
    "entry": ("intern", "fresher", "junior", "trainee", "graduate", "associate"),
    "senior": ("senior", "staff", "principal", "architect", "lead engineer"),
    "lead": ("lead", "head", "manager", "director", "vp", "cto"),
}

CURRENCY_SYMBOLS = {"$": "USD", "₹": "INR", "€": "EUR", "£": "GBP", "¥": "JPY", "₩": "KRW"}
CURRENCY_WORDS = {
    "usd": "USD",
    "inr": "INR",
    "eur": "EUR",
    "gbp": "GBP",
    "cad": "CAD",
    "aud": "AUD",
    "aed": "AED",
    "sgd": "SGD",
    "jpy": "JPY",
    "rs ": "INR",
    "euro": "EUR",
    "pounds": "GBP",
}

SALARY_UNITS = [
    ("cr", 10_000_000),
    ("crore", 10_000_000),
    ("lpa", 100_000),
    ("lakh", 100_000),
    ("lakhs", 100_000),
    ("lacs", 100_000),
    ("lac", 100_000),
    ("l", 100_000),
    ("million", 1_000_000),
    ("mn", 1_000_000),
    ("m", 1_000_000),
    ("thousand", 1_000),
    ("k", 1_000),
]

_NUMBER_RE = re.compile(
    r"(\d[\d,]*\.?\d*)\s*(cr|crore|lpa|lakhs?|lacs?|l|million|mn|m|thousand|k)?\s*(per\s*)?(month|mo|hr|hour|year|yr|annum|pa)?",
    re.IGNORECASE,
)
_EXPERIENCE_RE = re.compile(
    r"(?:(\d{1,2})\s*(?:to|–|-)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?|y))|(?:(\d{1,2})\s*\+?\s*(?:years?|yrs?|y))",
    re.IGNORECASE,
)


@dataclass
class NormalizedJob:
    posting_id: str = ""
    source: str = ""
    title: str = ""
    company: str = ""
    location: str = ""
    remote: bool = False
    salary_min: int = 0
    salary_max: int = 0
    currency: str = ""
    experience_min: int = 0
    experience_max: int = 0
    skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    department: str = ""
    employment_type: str = ""
    description: str = ""
    apply_url: str = ""
    recruiter: str = ""
    posted_at: datetime | None = None
    benefits: list[str] = field(default_factory=list)
    visa_sponsorship: bool = False
    relocation: bool = False
    url: str = ""
    normalized_hash: str = ""

    def build_hash(self) -> str:
        key = "|".join(
            [
                self.source.lower(),
                self.title.lower(),
                self.company.lower(),
                self.location.lower(),
                self.employment_type.lower(),
            ]
        )
        self.normalized_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()[:48]
        return self.normalized_hash


def clean_text(value: str) -> str:
    return " ".join((value or "").split())


def parse_salary(text: str) -> tuple[float | None, float | None, str]:
    if not text:
        return None, None, ""
    lowered = clean_text(text).lower()
    currency = ""
    for symbol, code in CURRENCY_SYMBOLS.items():
        if symbol in text:
            currency = code
            break
    if not currency:
        for word, code in CURRENCY_WORDS.items():
            if word in lowered:
                currency = code
                break
    annualize = 1.0
    if re.search(r"per\s*(month|mo)\b|monthly|/mo\b", lowered):
        annualize = 12.0
    elif re.search(r"per\s*(hr|hour)\b|hourly|/hr\b", lowered):
        annualize = 2080.0
    matches = list(_NUMBER_RE.finditer(lowered))
    amounts: list[float] = []
    for idx, m in enumerate(matches):
        raw = m.group(1).replace(",", "")
        try:
            number = float(raw)
        except ValueError:
            continue
        unit = (m.group(2) or "").lower()
        period = (m.group(4) or "").lower()
        if not unit:
            for j in range(idx + 1, len(matches)):
                gap = matches[j].start() - m.end()
                if gap > 6:
                    break
                if matches[j].group(2) or matches[j].group(4):
                    unit = (matches[j].group(2) or "").lower()
                    if matches[j].group(4):
                        period = matches[j].group(4).lower()
                    break
        factor = 1.0
        for name, value in SALARY_UNITS:
            if name == unit:
                factor = value
                break
        if not unit and 0 < number < 1000:
            factor = 1000.0
        if period in ("month", "mo"):
            annualize = max(annualize, 12.0)
        elif period in ("hr", "hour"):
            annualize = max(annualize, 2080.0)
        amounts.append(number * factor * annualize)
    if not amounts:
        return None, None, currency
    lo, hi = min(amounts), max(amounts)
    if len(amounts) == 1:
        return int(lo), None, currency
    return int(lo), int(hi), currency


def parse_experience(text: str) -> tuple[int | None, int | None]:
    if not text:
        return None, None
    lowered = clean_text(text).lower()
    if any(w in lowered for w in ("fresher", "entry level", "0 years", "graduate")):
        return 0, 0
    m = _EXPERIENCE_RE.search(lowered)
    if m:
        if m.group(1) and m.group(2):
            return int(m.group(1)), int(m.group(2))
        if m.group(3):
            value = int(m.group(3))
            return value, value
    return None, None


def detect_remote(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in REMOTE_MARKERS)


def detect_visa(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in VISA_MARKERS)


def detect_relocation(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in RELOCATION_MARKERS)


def detect_employment_type(text: str) -> str:
    lowered = (text or "").lower()
    if "part-time" in lowered or "part time" in lowered:
        return "Part-time"
    if "intern" in lowered:
        return "Internship"
    if "contract" in lowered:
        return "Contract"
    if "freelance" in lowered:
        return "Freelance"
    if "full-time" in lowered or "full time" in lowered:
        return "Full-time"
    return ""


def detect_seniority(title: str) -> str:
    lowered = (title or "").lower()
    for level, markers in SENIOR_MARKERS.items():
        for marker in markers:
            if marker in lowered:
                return level
    return "mid"


def detect_skills(title: str, description: str) -> list[str]:
    haystack = f"{title} {description}".lower()
    found: list[str] = []
    for skill in SKILL_KEYWORDS:
        pattern = re.compile(rf"\b{re.escape(skill)}\b")
        if pattern.search(haystack):
            found.append(skill)
    return sorted(set(found))


def normalize(raw: RawJob) -> NormalizedJob:
    title = clean_text(raw.title)
    company = clean_text(raw.company)
    location = clean_text(raw.location)
    if not company and raw.raw:
        company = clean_text(raw.raw.get("company_name", "") or raw.raw.get("companyName", ""))
    salary_min, salary_max, currency = parse_salary(
        raw.salary_raw_text or str(raw.raw.get("salaryRange", "") or "")
        if isinstance(raw.raw, dict)
        else ""
    )
    if salary_min is None:
        salary_min = int(raw.salary_min or 0) or 0
        salary_max = int(raw.salary_max or 0) or 0
        currency = currency or raw.currency or ""
    experience_min, experience_max = parse_experience(f"{title} {raw.description}")
    description = clean_text(raw.description)
    skills = list(dict.fromkeys(raw.skills + detect_skills(title, description)))
    employment_type = (
        detect_employment_type(f"{title} {raw.employment_type} {description}")
        or raw.employment_type
    )
    remote = raw.remote or detect_remote(f"{title} {location}")
    visa = raw.visa_sponsorship or detect_visa(description)
    relocation = raw.relocation or detect_relocation(description)
    if salary_min and salary_max:
        pass
    elif salary_min and not salary_max:
        salary_max = salary_min
    normalized = NormalizedJob(
        posting_id=raw.source_id,
        source=raw.source,
        title=title,
        company=company,
        location=location,
        remote=bool(remote),
        salary_min=int(salary_min or 0),
        salary_max=int(salary_max or 0),
        currency=currency or "",
        experience_min=int(experience_min or 0),
        experience_max=int(experience_max or 0),
        skills=skills,
        department=clean_text(raw.department),
        employment_type=clean_text(employment_type),
        description=description,
        apply_url=clean_text(raw.apply_url) or raw.url,
        recruiter=clean_text(raw.recruiter),
        posted_at=raw.posted_at,
        benefits=list(dict.fromkeys(raw.benefits)),
        visa_sponsorship=bool(visa),
        relocation=bool(relocation),
        url=raw.url,
    )
    normalized.build_hash()
    return normalized
