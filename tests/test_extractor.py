from shared.connectors.base import RawJob
from shared.jobs.extractor import (
    detect_employment_type,
    detect_remote,
    detect_skills,
    detect_visa,
    normalize,
    parse_experience,
    parse_salary,
)


def test_salary_usd_k():
    lo, hi, cur = parse_salary("$120k - $150k per year")
    assert (lo, hi, cur) == (120000, 150000, "USD")


def test_salary_indian_lpa():
    lo, hi, cur = parse_salary("₹12-18 LPA")
    assert (lo, hi, cur) == (1200000, 1800000, "INR")


def test_salary_indian_lakh_short():
    lo, hi, cur = parse_salary("30-40L")
    assert (lo, hi, cur) == (3000000, 4000000, "")


def test_salary_euro_range():
    lo, hi, cur = parse_salary("€50k-€60k")
    assert (lo, hi, cur) == (50000, 60000, "EUR")


def test_salary_monthly_annualized():
    lo, hi, cur = parse_salary("$6k per month")
    assert (lo, hi) == (72000, None)


def test_salary_single_value():
    lo, hi, cur = parse_salary("120k")
    assert (lo, hi) == (120000, None)


def test_salary_no_text():
    assert parse_salary("") == (None, None, "")
    assert parse_salary("competitive") == (None, None, "")


def test_experience_range():
    assert parse_experience("Requires 3-5 years of experience") == (3, 5)
    assert parse_experience("3 to 5 yrs") == (3, 5)


def test_experience_min_plus():
    assert parse_experience("5+ years in backend") == (5, 5)


def test_experience_fresher():
    assert parse_experience("Fresher") == (0, 0)


def test_remote_detection():
    assert detect_remote("Fully remote role")
    assert detect_remote("Work from home ok")
    assert not detect_remote("Onsite Bengaluru")


def test_visa_detection():
    assert detect_visa("We offer visa sponsorship for the right candidate")
    assert not detect_visa("Local candidates only")


def test_employment_type():
    assert detect_employment_type("Full-time position") == "Full-time"
    assert detect_employment_type("Contract role") == "Contract"
    assert detect_employment_type("Internship") == "Internship"


def test_skill_detection():
    skills = detect_skills(
        "Senior Python Engineer",
        "Strong experience with Docker, Kubernetes and AWS, PostgreSQL and FastAPI",
    )
    assert "python" in skills
    assert "docker" in skills
    assert "kubernetes" in skills
    assert "aws" in skills
    assert "postgresql" in skills
    assert "fastapi" in skills
    assert "react" not in skills


def test_normalize_builds_hash_and_fields():
    raw = RawJob(
        source="remoteok",
        source_id="r1",
        title="Backend Engineer",
        company="Acme",
        location="Remote",
        remote=True,
        salary_raw_text="$130k-$160k",
        skills=["python"],
        description="Python + AWS. 3-5 years. Visa sponsorship available. Full-time.",
    )
    job = normalize(raw)
    assert job.title == "Backend Engineer"
    assert job.remote is True
    assert job.salary_min == 130000
    assert job.salary_max == 160000
    assert job.experience_min == 3
    assert job.experience_max == 5
    assert job.visa_sponsorship is True
    assert job.employment_type == "Full-time"
    assert job.normalized_hash and len(job.normalized_hash) == 48


def test_normalize_dedup_hash_stable():
    raw1 = RawJob(source="x", source_id="1", title="SWE", company="Co", location="Remote")
    raw2 = RawJob(source="x", source_id="2", title="SWE", company="Co", location="Remote")
    assert normalize(raw1).normalized_hash == normalize(raw2).normalized_hash


def test_normalize_different_location_different_hash():
    raw1 = RawJob(source="x", source_id="1", title="SWE", company="Co", location="Remote")
    raw2 = RawJob(source="x", source_id="2", title="SWE", company="Co", location="Bengaluru")
    assert normalize(raw1).normalized_hash != normalize(raw2).normalized_hash
