"""Exercise the cross-project join without contacting publishers during the build."""

import gzip
import json


def check_bank_comparison(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 820})
    bank, cik = "Example Bank", "0000000123"
    source = "https://www.sec.gov/Archives/example"
    digest = "a" * 64
    capture = "history/2026-01-01T120000Z.json"
    routes = {
        "/obsiledger/data/settings.json": {
            "firm": bank,
            "filings": {bank: ["EX", cik]},
        },
        "/obsiledger/data/reports.json": {
            "2025": {
                "url": "https://www.obsi.ca/example.pdf",
                "rows": [[bank, 3, 17, 12, 8, 2]],
            },
            "2024": {"rows": []},
        },
        "/filingdelta/data/index.json": {"latest": capture},
        "/filingdelta/data/"
        + capture: {
            "capturedAt": "2026-01-01",
            "companies": [{"cik": cik, "displayName": bank, "digest": digest}],
        },
    }
    for path, data in routes.items():
        page.route(
            base + path,
            lambda route: route.fulfill(json=routes[route.request.url[len(base) :]]),
        )
    facts = [
        {
            "start": None,
            "end": "2025-10-31",
            "value": 123456,
            "last": {"form": "40-F", "filed": "2025-12-01", "url": source},
        },
        {"start": None, "end": "2025-09-30", "value": 999},
    ]
    company = {"cik": cik, "metrics": [{"id": "ifrs-full:Assets", "facts": facts}]}
    page.route(
        base + "/filingdelta/data/companies/" + digest + ".bin",
        lambda r: r.fulfill(body=gzip.compress(json.dumps(company).encode())),
    )
    page.route(
        base + "/filingdelta/model.mjs",
        lambda r: r.fulfill(
            content_type="text/javascript",
            body="export const periodsFor=(m,u)=>u==='CAD'?m?.facts||[]:[],safeSourceURL=u=>u;",
        ),
    )
    try:
        page.goto(base + "/connections/bank-complaints/")
        page.locator('#explorer a[href="' + source + '"]').wait_for()
        assert "CAD 123,456" in page.inner_text("#explorer")
        assert "12 cases opened" in page.inner_text("#comparison-answer")
        assert "No unambiguous figure" in page.inner_text("#explorer")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.select_option("#year", "2024")
        page.wait_for_function(
            "document.querySelector('#comparison-answer').textContent.includes('No OBSI row')"
        )
        assert "123,456" not in page.inner_text("#explorer")
        assert "year=2024" in page.url
    finally:
        page.close()
