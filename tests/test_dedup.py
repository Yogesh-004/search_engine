from types import SimpleNamespace

from shared.jobs.dedup import find_existing
from shared.jobs.extractor import NormalizedJob


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value


class FakeSession:
    def __init__(self, *results):
        self.results = list(results)
        self.calls = 0

    async def execute(self, statement):
        index = self.calls
        self.calls += 1
        value = self.results[index] if index < len(self.results) else None
        return FakeResult(value)


def _normalized():
    job = NormalizedJob(source="x", title="SWE", company="Co", location="Remote")
    job.build_hash()
    return job


async def test_find_existing_returns_duplicate():
    existing = SimpleNamespace(id=9)
    session = FakeSession(existing)
    found = await find_existing(session, _normalized(), source=None)
    assert found is existing


async def test_find_existing_returns_none():
    session = FakeSession(None)
    found = await find_existing(session, _normalized(), source=None)
    assert found is None


async def test_find_existing_by_posting_id():
    source = SimpleNamespace(id=5)
    posting_duplicate = SimpleNamespace(id=11)
    session = FakeSession(None, posting_duplicate)
    normalized = _normalized()
    normalized.posting_id = "external-1"
    found = await find_existing(session, normalized, source=source)
    assert found is posting_duplicate
