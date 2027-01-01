"""Exercise live error groups and the separate, public scheduled check history."""
from playwright.sync_api import expect

HEADERS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization"}
AT = "2020-11-20T03:00:00Z"
BEFORE = "2020-11-20T01:00:00Z"
AFTER = "2020-11-20T04:00:00Z"


def mock_errors(page):
    calls = []
    row = dict(route="/api/inspectiontrail/search", status=502, code="inspection_source_changed",
               count=3, first_at=BEFORE, last_at=AT, last_ok_at=AFTER)
    rows = [row, dict(row, route="/api/parcelbench/rates",status=429,code="daily_limit",count=1,last_ok_at=None),
            dict(row, route="/api/newspapers/search",status=403,code="loc_http_403",count=1,last_ok_at=AT)]

    tests = [dict(origin="worker",route=row["route"],status=502,code=row["code"],tested_at=AT,recovered_at=None)]
    def read(route):
        if route.request.method == "OPTIONS":
            route.fulfill(status=204,headers=HEADERS)
            return
        assert route.request.headers.get("authorization") == "Bearer test-credential"
        if route.request.method == "POST":
            tests.append(dict(tests[0]))
            route.fulfill(headers=HEADERS,json=dict(recorded=True,status=502,code=row["code"]))
            return
        if len(calls) >= 5 and page.url.endswith("#errors"):
            route.fulfill(status=401,headers=HEADERS,json={"error":"Owner sign-in required."})
            return
        days = int(route.request.url.split("?days=")[1])
        calls.append(days)
        report = dict(days=days,generated_at=AFTER,rows=rows if days != 1 else [],truncated=days == 30,tests=tests)
        if days==30:
            # Filtering for the older refusal must not hide a newer timeout.
            paper=dict(rows[-1],last_at=BEFORE)
            report.update(rows=[row, paper, dict(rows[-1],status=504,code='loc_timeout')])
        if days==7:
            report.update(archive_at=AFTER,recording=[dict(day=AT[:10],stage='Network and country',failures=2,last_at=AT)])
            metric=dict(day=AT[:10],route=row['route'],sample=1,status=200,code='ok',hits=9,elapsed_ms=1800,first_at=AT)
            report['daily']=[metric,dict(metric,status=502,code=row['code'],hits=1,elapsed_ms=600,sample=0)]
        route.fulfill(headers=HEADERS,json=report if len(calls) != 5 else {"error":"Unexpected"})

    page.route("https://collector.test/admin/errors**", read)
    return calls


def exercise_errors(page, calls, sample_requests):
    expect(page.locator("#attention-list")).to_contain_text("2 failure groups without a later success")
    expect(page.locator("#attention-list")).to_contain_text("Overdue")
    expect(page.locator("#attention-list")).to_contain_text("Could not read this report")
    expect(page.locator("#attention-list")).to_contain_text("No open submissions")
    expect(page.locator("#attention-list")).to_contain_text("1 retained test in Live errors")
    expect(page.locator('#attention-list li:has([data-source="samples"]) strong')).to_have_text('1 failed')
    expect(page.locator('#attention-list li:has([data-source="worker"]) strong')).to_have_text('2 routes to check')
    expect(page.locator('#monitor-delay')).to_be_visible()
    assert calls == [7] and len(sample_requests)==1
    assert not page.locator("#dashboard > section > details[open]").count()
    page.set_viewport_size({"width":320, "height":900})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#toggle-reports").click()
    expect(page.locator("#toggle-reports")).to_have_attribute("aria-expanded","true")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    all_links = page.locator("#admin-links a").count()
    page.fill("#find-report","sqlite")
    expect(page.locator("#admin-links a:visible")).to_have_attribute("href","#vps")
    page.fill("#find-report","d1")
    expect(page.locator("#admin-links a:visible")).to_have_attribute("href","#cloudflare")
    page.fill("#find-report","indexing progress")
    expect(page.locator("#admin-links a:visible")).to_have_count(1)
    expect(page.locator("#admin-links a:visible")).to_have_attribute("href","#search-crawl")
    page.fill("#find-report","mark browser")
    expect(page.locator("#admin-links a:visible")).to_have_attribute("href","#my-traffic")
    page.fill("#find-report","no-such-report")
    expect(page.locator("#find-empty")).to_be_visible()
    page.press("#find-report","Escape")
    expect(page.locator("#admin-links a:visible")).to_have_count(all_links)
    detail=page.locator('#attention-list li:has([data-source="worker"]) details')
    expect(detail.locator("span")).to_be_hidden()
    detail.locator("summary").click()
    expect(detail.locator("span")).to_be_visible()
    detail.locator("summary").click()
    page.get_by_role("link", name="Read inbox").click()
    expect(page.locator("#feedback")).to_be_visible()
    page.locator("#statistics-panel summary").first.click()
    page.set_viewport_size({"width":1280, "height":900})
    page.get_by_role("link", name="Inspect log", exact=True).click()
    expect(page.locator("#worker-log")).to_be_visible()
    panel = page.locator("#errors")
    expect(panel).to_contain_text("5 recorded failures")
    expect(page.locator("#errors-recording")).to_contain_text("2 failed statistics operations")
    expect(page.locator("#errors-recording")).to_contain_text("Network and country × 2")
    assert "Inspection Trail" in panel.inner_text() and "Later success recorded" in panel.inner_text()
    assert "Headline Vault and Old News Oddities" in panel.inner_text()
    assert "Order unknown" in panel.inner_text()
    expect(page.locator("#errors-tests")).to_contain_text("Deployed Worker test")
    page.get_by_text("Test Inspection Trail error logging",exact=True).click()
    page.get_by_role("button",name="Run and record a 502 test").click()
    expect(page.locator("#errors-tests")).to_contain_text("Recorded tests · 2")
    samples = page.locator("#errors-samples")
    samples.get_by_text("Latest failures and recoveries",exact=False).click()
    expect(samples).to_contain_text("Outside shared Worker")
    assert "Overdue" in samples.inner_text() and "1 of 2 checks failed" in samples.inner_text()
    assert "Failed sample" in samples.inner_text() and "Recovered" in samples.inner_text()
    assert not samples.locator("img").count() and "Passing samples" not in samples.inner_text()
    expect(panel.locator('.lookup-metrics')).to_contain_text('90.0%')
    expect(panel.locator('.lookup-metrics')).to_contain_text('240 ms')
    page.get_by_label('Traffic',exact=True).select_option('1')
    expect(panel.locator('.lookup-metrics')).to_contain_text('100%')
    page.get_by_text('Daily results in UTC',exact=True).click()
    expect(panel.locator('.lookup-trend')).to_contain_text('No recorded requests')
    page.locator('#errors-cause').select_option('format')
    expect(page.locator('#errors-list article')).to_have_count(1)
    page.locator('#errors-totals button[value="all"]').click()
    large_type = page.add_style_tag(content="#errors { font-size: 120% }")
    for width in (320,375,1280):
        page.set_viewport_size({"width":width, "height":900})
        overflow = panel.evaluate("""el => [...el.querySelectorAll('*')].filter(node =>
            node.getBoundingClientRect().right > el.getBoundingClientRect().right + 1
        ).map(node => node.id || node.tagName)""")
        assert not overflow, (width, overflow)
        assert panel.evaluate("el => el.scrollWidth <= el.clientWidth"), width
    large_type.evaluate("el => el.remove()")
    page.fill("#errors-find","Inspection Trail")
    assert page.locator("#errors-list article").count() == 1
    page.select_option("#errors-show","open")
    assert "No groups match" in panel.inner_text()
    page.fill("#errors-find","")
    assert page.locator("#errors-list article").count() == 2
    page.select_option("#errors-show","limited")
    assert page.locator("#errors-list article").count() == 1 and "HTTP 429" in panel.inner_text()
    page.select_option("#errors-days","1")
    expect(panel).to_contain_text("No non-test Worker failures")
    page.select_option("#errors-days","30")
    expect(panel).to_contain_text("At least 5 recorded failures")
    page.select_option('#errors-show','all')
    page.fill('#errors-find','loc_http_403')
    expect(page.locator('#errors-list')).to_contain_text('No confirmed success after the latest failure')
    page.select_option('#errors-show','later')
    expect(page.locator('#errors-list article')).to_have_count(0)
    assert len(sample_requests) == 1
    page.click("#errors-refresh")
    expect(panel).to_contain_text("Error log unavailable")
    assert not page.locator("#errors-list article").count()
    expect(samples).to_contain_text("Failed sample")
    assert len(sample_requests) == 2
    assert calls == [7,7,1,30,30]


def mock_samples(page, sample_requests):
    failed = dict(id="test", name="Failed sample", tool="nightfinder", url="https://example.org/forecast",
                  ok=False,status=502,detail="Missing results",ms=123,since=BEFORE,last_ok=None,
                  last_failure=AT,consecutive=2)
    passed = dict(failed,id="ok",name="Recovery sample",url="javascript:bad()",ok=True,status=200,
                  detail="Passed",last_ok=AT,last_failure=BEFORE)
    report = dict(schema=1, checked_at=AT, run_id="123", checks=[failed,passed],
                  events=[dict(passed,at=AT,run_id="123",detail="<img>")])

    def read(route):
        sample_requests.append(route.request.url)
        assert "authorization" not in route.request.headers
        route.fulfill(json=report, headers={"Access-Control-Allow-Origin":"*"})

    page.route("https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/service-checks.json",read)
    return report
