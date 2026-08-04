from types import SimpleNamespace

from shared.ai.embeddings import cosine_similarity
from shared.matching.engine import compute_match


def _job(**overrides):
    defaults = dict(
        id=1,
        remote=True,
        visa_sponsorship=True,
        location="Remote",
        salary_min=50000,
        salary_max=100000,
        skills=["python", "aws"],
        ai_metadata={"seniority": "senior", "difficulty": 3},
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _profile(**overrides):
    defaults = dict(
        embedding=[1.0, 0.0, 0.0, 0.0],
        skills=["python", "aws", "docker"],
        remote_only=True,
        visa_needed=False,
        locations=["Remote"],
        relocation_ok=True,
        salary_max=150000,
        desired_seniority="senior",
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_cosine_similarity_basics():
    assert cosine_similarity([1, 0], [1, 0]) == 1.0
    assert cosine_similarity([1, 0], [0, 1]) == 0.0
    assert cosine_similarity([], [1, 2]) == 0.0
    assert cosine_similarity([1, 2, 3], [1, 2, 3, 4]) == 0.0


def test_perfect_match_scores_100():
    match = compute_match(_profile(), _job(), job_embedding=[1.0, 0.0, 0.0, 0.0])
    assert match.score == 100.0
    assert match.missing_skills == []
    assert match.priority == "critical"


def test_missing_skills_reported():
    job = _job(skills=["python", "java"])
    match = compute_match(_profile(), job, job_embedding=[1.0, 0.0, 0.0, 0.0])
    assert match.missing_skills == ["java"]
    assert 0 < match.score < 100


def test_remote_only_penalty():
    job = _job(remote=False, location="Bengaluru")
    match = compute_match(_profile(), job, job_embedding=[1.0, 0.0, 0.0, 0.0])
    assert match.breakdown["filters"] < 1.0
    assert match.score < 90


def test_salary_above_budget_penalty():
    job = _job(salary_min=200000)
    match = compute_match(_profile(), job, job_embedding=[1.0, 0.0, 0.0, 0.0])
    assert match.breakdown["filters"] < 1.0


def test_seniority_mismatch_reduces_score():
    profile = _profile(desired_seniority="entry")
    job = _job()
    match = compute_match(profile, job, job_embedding=[1.0, 0.0, 0.0, 0.0])
    assert match.breakdown["seniority"] < 1.0


def test_low_embedding_similarity_lowers_score():
    match = compute_match(_profile(), _job(), job_embedding=[0.0, 1.0, 0.0, 0.0])
    assert match.score < 100
    assert match.breakdown["embedding"] == 0.0


def test_interview_difficulty_scaling():
    job = _job()
    job.ai_metadata = {"seniority": "senior", "difficulty": 5}
    match = compute_match(_profile(), job, job_embedding=[1.0, 0.0, 0.0, 0.0])
    assert match.interview_difficulty == 10.0
