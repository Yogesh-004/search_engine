import httpx

from shared.connectors.base import RawJob
from shared.connectors.registry import all_connectors, get_connector, get_connector_class
from shared.jobs.extractor import normalize


def test_registry_has_all_platforms():
    slugs = {c["slug"] for c in all_connectors()}
    expected = {
        "linkedin",
        "indeed",
        "naukri",
        "foundit",
        "glassdoor",
        "wellfound",
        "cutshort",
        "instahyre",
        "hirist",
        "monster",
        "remoteok",
        "weremotely",
        "angellist",
        "greenhouse",
        "lever",
        "ashby",
        "workday",
        "smartrecruiters",
        "taleo",
        "successfactors",
        "bamboohr",
        "zoho",
        "icims",
    }
    assert expected.issubset(slugs)
    assert len(expected) == 23
    for info in all_connectors():
        assert info["name"]
        assert 1 <= info["priority"] <= 4


def test_get_connector_class_resolves():
    import pytest

    cls = get_connector_class("greenhouse")
    assert cls.slug == "greenhouse"
    with pytest.raises(KeyError):
        get_connector_class("nope")


async def test_remoteok_connector_with_mock_transport():
    payload = [
        {"id": "api-placeholder"},
        {
            "id": "r1",
            "position": "Backend Engineer",
            "company": "MockCorp",
            "location": "Remote",
            "salary": "$120k-$150k",
            "tags": ["python", "aws"],
            "date": "2024-01-15",
            "url": "https://remoteok.com/jobs/r1",
            "description": "<p>Python backend with AWS</p>",
        },
    ]

    async def handler(request):
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    connector = get_connector("remoteok", session=httpx.AsyncClient(transport=transport))
    jobs = await connector.fetch_jobs()
    await connector.close()
    assert len(jobs) == 1
    job = jobs[0]
    assert isinstance(job, RawJob)
    assert job.title == "Backend Engineer"
    assert job.company == "MockCorp"
    assert job.remote is True
    normalized = normalize(job)
    assert normalized.salary_min == 120000
    assert normalized.salary_max == 150000
    assert "python" in normalized.skills
    assert "aws" in normalized.skills


async def test_greenhouse_connector_with_mock_transport():
    payload = {
        "jobs": [
            {
                "id": 101,
                "title": "Staff Engineer",
                "company_name": "BoardCo",
                "location": {"name": "Remote, US"},
                "content": "<div><h1>Staff Engineer</h1><p>Build things with Python</p></div>",
                "absolute_url": "https://boards.greenhouse.io/acme/jobs/101",
                "updated_at": "2024-02-01T10:00:00Z",
            }
        ]
    }

    async def handler(request):
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    connector = get_connector(
        "greenhouse", config={"board_token": "acme"}, session=httpx.AsyncClient(transport=transport)
    )
    jobs = await connector.fetch_jobs()
    await connector.close()
    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Staff Engineer"
    assert job.company == "BoardCo"
    assert job.remote is True
    assert "python" in job.description.lower() or "python" in job.description
    assert job.apply_url.endswith("101")


async def test_html_connector_parses_mock_page():
    html = """
    <html><body>
      <div class="job">
        <h2 class="title">Full Stack Developer</h2>
        <span class="company">WebCorp</span>
        <span class="location">Remote - Global</span>
        <p class="description">React and Node.js role</p>
      </div>
      <div class="job">
        <h2 class="title">Data Engineer</h2>
        <span class="company">DataCorp</span>
        <span class="location">New York</span>
      </div>
    </body></html>
    """

    async def handler(request):
        return httpx.Response(200, text=html)

    transport = httpx.MockTransport(handler)
    connector = get_connector(
        "html",
        config={
            "jobs_url": "https://example.com/jobs",
            "list_selector": "div.job",
            "item_mapping": {
                "title": "h2.title",
                "company": "span.company",
                "location": "span.location",
                "description": "p.description",
            },
        },
        session=httpx.AsyncClient(transport=transport),
    )
    jobs = await connector.fetch_jobs()
    await connector.close()
    assert len(jobs) == 2
    assert jobs[0].title == "Full Stack Developer"
    assert jobs[0].remote is True
    assert jobs[1].remote is False
