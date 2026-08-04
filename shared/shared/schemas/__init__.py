from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(BaseModel):
    message: str


class HealthOut(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    checks: list[dict[str, Any]]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    is_admin: bool
    created_at: datetime


class ProfileUpdate(BaseModel):
    headline: str | None = None
    summary: str | None = None
    skills: list[str] | None = None
    locations: list[str] | None = None
    remote_only: bool | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    currency: str | None = None
    employment_types: list[str] | None = None
    visa_needed: bool | None = None
    relocation_ok: bool | None = None
    years_experience: float | None = None
    desired_seniority: str | None = None
    resume_url: str | None = None


class ProfileOut(BaseModel):
    id: int
    user_id: int
    headline: str
    summary: str
    skills: list[str]
    locations: list[str]
    remote_only: bool
    salary_min: int
    salary_max: int
    currency: str
    employment_types: list[str]
    visa_needed: bool
    relocation_ok: bool
    years_experience: float
    desired_seniority: str
    resume_url: str


class PreferencesUpdate(BaseModel):
    notification_channels: list[str] | None = None
    match_threshold: int | None = Field(default=None, ge=0, le=100)
    quiet_hours: dict[str, Any] | None = None
    filters: dict[str, Any] | None = None


class PreferencesOut(BaseModel):
    id: int
    user_id: int
    notification_channels: list[str]
    match_threshold: int
    quiet_hours: dict[str, Any]
    filters: dict[str, Any]


class CompanyCreate(BaseModel):
    name: str
    domain: str = ""
    website: str = ""
    career_url: str = ""
    ats_type_id: int | None = None
    industry: str = ""
    headquarters_location: str = ""
    size_range: str = ""
    funding: dict[str, Any] = Field(default_factory=dict)
    priority: int = Field(default=3, ge=1, le=4)
    hiring_frequency: float = 1.0
    discovery_source: str = "manual"
    source_urls: list[str] = Field(default_factory=list)


class CompanyOut(ORMModel):
    id: int
    name: str
    domain: str
    website: str
    career_url: str
    ats_type_id: int | None
    industry: str
    headquarters_location: str
    size_range: str
    funding: dict[str, Any]
    priority: int
    hiring_frequency: float
    discovery_source: str
    is_enabled: bool
    created_at: datetime


class CareerPageCreate(BaseModel):
    company_id: int
    url: str
    ats_type_id: int | None = None
    discovery_source: str = "manual"
    check_interval_seconds: int | None = None
    is_enabled: bool = True


class CareerPageUpdate(BaseModel):
    check_interval_seconds: int | None = None
    is_enabled: bool | None = None
    ats_type_id: int | None = None
    priority: int | None = Field(default=None, ge=1, le=4)


class CareerPageOut(ORMModel):
    id: int
    company_id: int
    company_name: str = ""
    url: str
    ats_type_id: int | None
    ats_slug: str = ""
    discovery_source: str
    check_interval_seconds: int
    last_checked_at: datetime | None
    last_status: str
    checks_count: int
    failures_count: int
    is_enabled: bool
    priority: int
    created_at: datetime


class JobSourceOut(ORMModel):
    id: int
    slug: str
    name: str
    connector_type: str
    base_url: str
    priority: int
    enabled: bool
    last_run_at: datetime | None
    last_status: str
    jobs_found: int
    last_error: str


class JobOut(ORMModel):
    id: int
    posting_id: str
    source_id: int | None
    source_slug: str = ""
    title: str
    company_id: int | None
    company_name: str
    location: str
    remote: bool
    salary_min: int
    salary_max: int
    currency: str
    experience_min: int
    experience_max: int
    skills: list[str]
    preferred_skills: list[str]
    department: str
    employment_type: str
    description: str
    apply_url: str
    recruiter: str
    posted_at: datetime | None
    benefits: list[str]
    visa_sponsorship: bool
    relocation: bool
    is_duplicate: bool
    ai_summary: str
    ai_metadata: dict[str, Any]
    priority: int
    created_at: datetime


class AtsDetectRequest(BaseModel):
    url: str


class AtsDetectResponse(BaseModel):
    url: str
    ats_slug: str | None
    ats_name: str = ""
    confidence: float


class AtsTypeOut(ORMModel):
    id: int
    name: str
    slug: str
    parser_name: str
    is_active: bool


class ParseRequest(BaseModel):
    html: str | None = None
    payload: dict[str, Any] | None = None
    url: str = ""
    ats_slug: str | None = None


class MatchResultOut(BaseModel):
    job: JobOut
    score: float
    missing_skills: list[str]
    interview_difficulty: float
    resume_compatibility: float
    priority: str
    breakdown: dict[str, float]


class NotificationOut(ORMModel):
    id: int
    user_id: int
    job_id: int
    match_score: float
    channels: list[str]
    type: str
    payload: dict[str, Any]
    status: str
    created_at: datetime


class TimelinePoint(BaseModel):
    date: str
    jobs: int
    companies: int


class OverviewOut(BaseModel):
    total_jobs: int
    jobs_today: int
    jobs_this_week: int
    companies: int
    active_career_pages: int
    sources_enabled: int
    scrape_runs_ok: int
    scrape_runs_failed: int
    avg_check_interval_seconds: float
    processing_queue: dict[str, int]
    notifications_prepared: int
    system: dict[str, str]


class LogIngestRequest(BaseModel):
    service: str = ""
    level: str = "INFO"
    message: str
    event: dict[str, Any] = Field(default_factory=dict)


TokenResponse.model_rebuild()
