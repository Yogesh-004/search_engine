from shared.ats.detector import FINGERPRINTS, detect, detect_from_html, detect_from_url


def test_all_ats_slugs_registered():
    expected = {
        "greenhouse",
        "lever",
        "ashby",
        "workday",
        "taleo",
        "smartrecruiters",
        "successfactors",
        "bamboohr",
        "zoho",
        "icims",
    }
    assert expected.issubset(set(FINGERPRINTS.keys()))


def test_detect_greenhouse_url():
    assert detect_from_url("https://boards.greenhouse.io/acme/jobs/123") == "greenhouse"
    assert detect_from_url("https://boards-api.greenhouse.io/v1/boards/acme/jobs") == "greenhouse"


def test_detect_lever_url():
    assert detect_from_url("https://jobs.lever.co/acme/abc") == "lever"
    assert detect_from_url("https://api.lever.co/v0/postings/acme") == "lever"


def test_detect_ashby_url():
    assert detect_from_url("https://jobs.ashbyhq.com/acme") == "ashby"


def test_detect_workday_url():
    assert detect_from_url("https://acme.wd12.myworkdayjobs.com/en-US/Careers") == "workday"


def test_detect_taleo_url():
    assert detect_from_url("https://acme.taleo.net/careersection/ex/jobsearch.ftl") == "taleo"


def test_detect_from_html():
    html = '<html><body><div id="BambooHR-ATS-FAQs">jobs</div></body></html>'
    assert detect_from_html(html) == "bamboohr"


def test_detect_unknown_url_returns_none():
    assert detect_from_url("https://example.com/random/jobs") is None


def test_detect_combines_url_and_html():
    assert detect("https://example.com", '<div class="greenhouse_jobs_app">') == "greenhouse"
