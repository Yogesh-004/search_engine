from __future__ import annotations

from shared.connectors.html import HtmlConnector
from shared.connectors.registry import register


def _build_connector(
    slug: str, name: str, priority: int, jobs_url: str, list_selector: str, mapping: dict[str, str]
):
    bases = (HtmlConnector,)
    namespace = {
        "slug": slug,
        "name": name,
        "priority": priority,
        "jobs_url": jobs_url,
        "list_selector": list_selector,
        "item_mapping": mapping,
    }
    cls = type(f"{slug.title().replace('_', '')}Connector", bases, namespace)
    return register(cls)


_build_connector(
    "naukri",
    "Naukri",
    1,
    "https://www.naukri.com/software-developer-jobs",
    "article.jobTuple, section.jobTuple",
    {
        "title": "a.title, h2[class*=title]",
        "company": "a.subTitle, span.subTitle",
        "location": "span.locWdth, li.ellipsis",
        "description": "div.job-description",
    },
)

_build_connector(
    "foundit",
    "Foundit",
    2,
    "https://www.foundit.in/srp/results?query=software%20engineer",
    "div.job-card, div[data-job-item]",
    {
        "title": "h3[class*='title'], a[class*='jobTitle']",
        "company": "div[class*='company']",
        "location": "div[class*='location']",
    },
)

_build_connector(
    "wellfound",
    "Wellfound",
    1,
    "https://wellfound.com/role/s/all/remote-work",
    "div[data-test='job']",
    {
        "title": "a[data-test='job-title'], h2",
        "company": "a[data-test='company-name']",
        "location": "span[data-test='job-location']",
    },
)

_build_connector(
    "cutshort",
    "Cutshort",
    1,
    "https://cutshort.io/api/v1/public/jobs?sort=sticky",
    "",
    {
        "title": "h3",
        "company": "h5",
        "location": "span",
    },
)

_build_connector(
    "instahyre",
    "Instahyre",
    1,
    "https://www.instahyre.com/jobs/",
    "div.module.job-listing, li.job-item",
    {
        "title": "div.job-title, h2",
        "company": "span.company-name",
        "location": "span.location",
    },
)

_build_connector(
    "hirist",
    "Hirist",
    1,
    "https://www.hirist.com/web/jobs?jobFunctionIds=4",
    "div.search-result-item, div.job-card",
    {
        "title": "h2[class*='job-title'], a[class*='title']",
        "company": "div.company-info, p.company",
        "location": "div.job-desc, span[class*='location']",
    },
)

_build_connector(
    "monster",
    "Monster",
    2,
    "https://www.monster.com/jobs/search?q=software-engineer",
    "article[data-testid='job-card'], .js-emp-card",
    {
        "title": "h2 a, a[data-testid='job-card-title']",
        "company": "[data-testid='job-card-company'], .name",
        "location": "[data-testid='job-card-location'], .location",
    },
)

_build_connector(
    "angellist",
    "AngelList",
    2,
    "https://wellfound.com/startups/jobpostings",
    "section[data-testid='job'], div.job",
    {
        "title": "h2[class*='job-title'], a[data-testid='job-title']",
        "company": "p[class*='company']",
        "location": "span[class*='location']",
    },
)

_build_connector(
    "taleo",
    "Oracle Taleo",
    1,
    "",
    "tr[data-search-item], div.job",
    {
        "title": "a[data-search-item-title]",
        "location": "div[data-search-item-location]",
    },
)

_build_connector(
    "successfactors",
    "SAP SuccessFactors",
    1,
    "",
    "li.jobPagingHeader, tr[data-entity-id]",
    {
        "title": "a[data-view-name='job'], td[data-entity-fields]",
        "location": "td[data-entity-fields*='location']",
    },
)

_build_connector(
    "bamboohr",
    "BambooHR",
    1,
    "",
    "ul#board, div#BambooHR-ATS-FAQs, .job-list li",
    {
        "title": "h4.h2, a, .job-title",
        "location": ".job-location, .location",
    },
)

_build_connector(
    "icims",
    "iCIMS",
    1,
    "",
    "div[class*='job'], li[data-icims]",
    {
        "title": "a[href*='/job/'], .job-title",
        "location": ".job-location",
    },
)
