"""Check the private report form without sending an actual visitor report."""


def check_report(browser, url):
    context = browser.new_context()
    try:
        page = context.new_page()
        page.route("**/assets/service.mjs*", lambda route: route.fulfill(
            content_type="text/javascript", body='export const SERVICE = "' + url.replace('http:', 'https:') + '";'))
        requests = []

        def receive(route):
            if route.request.method == "OPTIONS":
                route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*",
                              "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type"})
                return
            requests.append(route.request.post_data_json)
            route.fulfill(status=429 if len(requests) == 1 else 201,
                          headers={"Access-Control-Allow-Origin": "*"}, json={"ok": True, "id": "test-receipt"})

        page.route("**/report", receive)
        page.goto(url + "/report/?tool=nightfinder")
        assert page.locator("#report-form").is_visible()
        page.wait_for_function("document.querySelector('#tool').selectedOptions[0].text === 'Nightfinder'")
        page.locator("#message").fill("The selected location disappeared when I reloaded the page.")
        page.get_by_role("button", name="Send private report").click()
        page.get_by_text("Too many reports", exact=False).wait_for()
        assert page.locator("#message").input_value().startswith("The selected location")
        page.get_by_role("button", name="Send private report").click()
        page.get_by_text("Your private report has been sent", exact=False).wait_for()
        assert len(requests) == 2 and requests[0] == requests[1]
        assert requests[1]["tool"] == "nightfinder"
        assert "test-receipt" in page.locator("#report-status").inner_text()
        page.goto(url + "/report/?tool=townheritage")
        page.wait_for_function("document.querySelector('#tool').value === 'townheritage' && !document.querySelector('#send-report').disabled")
        assert "Town Heritage" in page.locator("#tool option:checked").inner_text()
        page.locator("#message").fill("The selected heritage record is missing its title.")
        page.get_by_role("button", name="Send private report").click()
        page.get_by_text("Your private report has been sent", exact=False).wait_for()
        assert requests[-1]["tool"] == "townheritage"
        page.goto(url + "/report/")
        page.wait_for_function("!document.querySelector('#tool').disabled")
        assert page.locator("#tool option[value=townheritage]").count() == 1
        page.route("**/assets/service.mjs*", lambda route: route.fulfill(
            content_type="text/javascript", body='export const SERVICE = "";'))
        page.goto(url + "/report/?tool=nightfinder")
        page.get_by_text("Private reporting is currently unavailable", exact=False).wait_for()
        assert page.locator("#report-form").is_hidden()
        assert page.locator("#github").is_visible()
        from urllib.parse import parse_qs, urlsplit
        args = parse_qs(urlsplit(page.locator("#github").get_attribute("href")).query)
        assert "nightfinder" in args["title"][0].lower()
    finally:
        context.close()
    check_admin_traffic(browser, url)


def check_admin_traffic(browser, url):
    from playwright.sync_api import expect
    """Exercise daily and rolling reporting periods with private statistics served locally."""
    page = browser.new_page()
    try:
        page.route("https://api.github.com/repos/jsdyer/coolcode-admin/**",
                   lambda route: route.fulfill(status=404, headers={"Access-Control-Allow-Origin": "*"}))
        # Use a dedicated HTTPS origin so the test never reaches the collector.
        page.route("**/assets/service.mjs*", lambda route: route.fulfill(
            content_type="text/javascript", body='export const SERVICE = "https://collector.test";'))

        new_tool = False
        inbox_down = False
        traffic_state = "ok"
        requests = []

        def collector(route):
            headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization"}
            if route.request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
                return
            requests.append(route.request.url)
            if route.request.headers.get("authorization") != "Bearer test-credential":
                route.fulfill(status=401, headers=headers, json={"error": "Access denied"})
                return
            if inbox_down and route.request.url.endswith("/admin/reports"):
                route.fulfill(status=503, headers=headers)
                return
            if "/admin/vps?routes=" in route.request.url:
                hours = 24 if route.request.url.endswith("=24h") else 1
                end = 1479556800000
                payload = {"version":1, "start":end-hours*3600000, "first":end-1800000, "end":end,
                           "rows":[{"route":"/event-backup","method":"POST","status":204,
                                    "calls":hours*21,"singapore":12,"sgSource":10,"siteOrigin":17,"repeats":3,"pageviews":8}]}
            elif "/admin/stats?" in route.request.url:
                from traffic_browser import metrics_fixture
                if traffic_state == "down":
                    route.fulfill(status=503, headers=headers)
                    return
                payload = metrics_fixture(route.request.url)
                payload["counterReview"] = dict(eligible=4,toolShort=1,toolDistributed=0,
                    siteShort=0,siteDistributed=1,kept=2,checked="2026-11-19T06:00:00.000Z")
                if traffic_state == "unmeasured":
                    payload.update(tools=[], sitePages=[], daily=[], totalViews=0, available_from=None)
                if new_tool:
                    payload["tools"].append({"tool":"fresh-tool","views":2})
            else:
                payload = {"reports": []}
            route.fulfill(json=payload, headers=headers)

        public_headers = {"Access-Control-Allow-Origin": "*"}
        def counter(route):
            assert route.request.method == "GET"
            assert not {"authorization","referer","cookie"}.intersection(route.request.headers)
            route.fulfill(headers=public_headers, json={"first":"2026-10-01","last":"2026-11-19","views":28,
                "opens":{"first":"2026-11-19","last":"2026-11-19","views":2,"checked":"2026-11-19T06:00:00.000Z"},
                "filtered":{"first":"2026-11-19","last":"2026-11-19","views":4}})
        page.route("https://intake.coolcode.ca/total", counter)
        page.route("https://collector.test/**", collector)
        from admin_errors_browser import exercise_errors, mock_samples, mock_errors
        sample_requests = []
        samples = mock_samples(page, sample_requests)
        calls = mock_errors(page)
        page.route("https://api.github.com/repos/jsdyer/jsdyer.github.io/contents/collector-outcomes.json?**",
                   lambda route: route.fulfill(status=503,headers={"Access-Control-Allow-Origin":"*"}))
        page.goto(url + "/admin/")
        key = page.get_by_label("Owner GitHub token")
        unlock = page.get_by_role("button", name="Unlock admin")
        assert key.is_visible() and page.locator("#lineup").count() == 0 and not requests
        key.fill("wrong-token")
        unlock.click()
        page.get_by_text("Access was denied.", exact=False).wait_for()
        assert page.locator("#lineup").count() == 0
        assert len(requests) == 1 and "/admin/stats?" in requests[0]
        key.fill("test-credential")
        unlock.click()
        page.get_by_text("Private reports loaded.").wait_for(state="attached")
        summary_counts = page.locator("#quick-counts dd")
        summary_period = page.locator("#quick-period")
        expect(summary_period).to_contain_text("All recorded views · 7 days")
        expect(summary_counts).to_have_text(["10", "4", "6"])
        exercise_errors(page, calls, sample_requests)
        # Monitor requests are public. Only the normal owner routes receive a key.
        def public_probe(route):
            assert "authorization" not in route.request.headers
            route.fulfill(status=503, headers=public_headers, body="unavailable")
        page.route("https://coolcode.ca/**", public_probe)
        page.route("https://collector.test/health", lambda r: r.fulfill(json={"ok": True}, headers=public_headers))
        page.route("**/actions/workflows/service-monitor.yml/runs?**",
                   lambda r: r.fulfill(json={"workflow_runs": []}, headers=public_headers))
        # Operational usage is loaded only by the signed-in Cloudflare panel.
        cloudflare_requests = []
        def cloudflare_usage(route):
            headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization"}
            if route.request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
                return
            if not route.request.headers.get("authorization"):
                route.fulfill(status=401, json={"error": "Owner sign-in required."}, headers=headers)
                return
            assert route.request.headers.get("authorization") == "Bearer test-credential"
            cloudflare_requests.append(route.request.url)
            payload = {"start": "2026-11-18T12:00:00Z", "end": "2026-11-19T12:00:00Z",
                       "worker": {"requests": 10, "subrequests": 2, "outcomes": [{"status": "ok", "requests": 10}]},
                       "database": None if len(cloudflare_requests) == 1 else
                       {"readQueries": 5, "writeQueries": 1, "rowsRead": 17, "rowsWritten": 2}}
            if payload["database"]:
                from datetime import datetime, timedelta, timezone
                payload["account"] = {"start": "2026-11-19T00:00:00.000Z", "end": payload["end"],
                                      "rowsRead": 1200000, "rowsWritten": 68002}
                payload["accountWorkers"] = {"start": payload["account"]["start"], "end": payload["end"],
                                             "invocations": 17003}
                start = datetime(2026, 11, 18, 12, tzinfo=timezone.utc)
                end = 1479556800000
                payload["pressure"] = {"start":end-3600000,"end":end,
                    "minutes":[{"account":7,"visitor":6,"singapore":5} for _ in range(60)],
                    "locations":[{"code":"SIN","calls":300},{"code":"YVR","calls":60}]}
                payload["hourly"] = {"worker": [], "database": []}
                for i in range(24):
                    times = {"start": (start + timedelta(hours=i)).isoformat(),
                             "end": (start + timedelta(hours=i+1)).isoformat()}
                    worker = payload["worker"] if i == 1 else {"requests": 0, "subrequests": 0, "outcomes": []}
                    db = payload["database"] if i == 2 else dict.fromkeys(payload["database"], 0)
                    payload["hourly"]["worker"].append({**times, **worker})
                    payload["hourly"]["database"].append({**times, **db})
            route.fulfill(json=payload, headers=headers)
        page.route("https://coolcode-admin-metrics.jeffdyer.workers.dev/**", cloudflare_usage)
        page.get_by_role("link", name="Cloudflare usage", exact=True).click()
        page.get_by_text("D1 measurements unavailable for this interval.", exact=True).wait_for()
        page.get_by_text("Account-wide D1 measurements unavailable for this interval.", exact=True).wait_for()
        page.get_by_text("Account-wide Workers measurements unavailable for this interval.", exact=True).wait_for()
        assert not page.locator("#cloudflare-results meter").count()
        assert "10" in page.get_by_role("table", name="Visitor API", exact=True).inner_text()
        page.get_by_role("button", name="Refresh Cloudflare usage").click()
        page.get_by_role("table", name="Selected D1 database", exact=True).wait_for()
        expect(page.locator("#cloudflare-results")).not_to_contain_text("coolcode-outage")
        expect(page.locator("#cloudflare-results")).to_contain_text("of all writes to the selected D1 database")
        daily = page.locator("#cloudflare-results section").first
        expect(daily).to_contain_text("All Workers and D1 databases in this account")
        expect(daily).to_contain_text("≈17,003 of 100,000")
        expect(daily).to_contain_text("Estimated invocations")
        expect(daily.get_by_role("meter", name="Worker requests · estimate against daily limit")).to_have_attribute("value", "17003")
        expect(daily).to_contain_text("2026-11-19 00:00 to 12:00 UTC")
        expect(daily).to_contain_text("≈68,002 of 100,000")
        expect(page.locator("#cloudflare-results")).to_contain_text("Most rows written in a full hour")
        expect(page.locator("#cloudflare-results")).to_contain_text("The other 23 hours accounted for 0 rows.")
        expect(daily).to_contain_text("31,998 left")
        expect(daily).to_contain_text("1,200,000 of 5,000,000")
        expect(daily.get_by_role("meter", name="D1 rows written against daily limit")).to_have_attribute("value", "68002")
        expect(daily.get_by_role("meter", name="D1 rows read against daily limit")).to_have_attribute("max", "5000000")
        pressure = page.locator("#cloudflare-results .worker-hour")
        expect(pressure).to_contain_text("10,080 per day")
        expect(pressure).to_contain_text("83.3% of visitor API calls")
        pressure.get_by_label("Calls by minute metric").select_option(label="Singapore · visitor API")
        pressure.get_by_role("button",name="Peak minute · 5").click()
        expect(pressure.locator(".infra-readout")).to_contain_text("Singapore · visitor API · 5")
        routes = page.locator("#cloudflare-results .worker-routes")
        expect(routes).to_contain_text("21 sampled calls")
        routes.get_by_label("Compare").select_option("repeats")
        expect(routes.locator("tbody td").last).to_have_text("3")
        routes.get_by_label("Window").select_option("24h")
        expect(routes).to_contain_text("504 sampled calls")
        for width in (320,390,1280):
            page.set_viewport_size({"width":width,"height":844})
            for block in (pressure,routes):
                assert block.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
        chart = page.locator("#cloudflare-results .infra-grid .infra-chart").first
        assert chart.locator(".infra-bars button").count() == 24
        chart.locator("select").select_option(label="ok")
        chart.get_by_role("button", name="Full-hour peak · 10", exact=True).click()
        assert "ok · 10" in chart.locator(".infra-readout").inner_text()
        chart.locator(".infra-bars button").nth(1).press("ArrowRight")
        assert "ok · 0" in chart.locator(".infra-readout").inner_text()
        db_chart = page.locator("#cloudflare-results .infra-chart").last
        db_chart.locator("select").select_option(label="Rows read")
        db_chart.locator(".infra-bars button").nth(2).click()
        assert "Rows read · 17" in db_chart.locator(".infra-readout").inner_text()
        assert len(cloudflare_requests) == 2
        page.get_by_role("link", name="Service status", exact=True).click()
        page.get_by_text("3 of 4 checks need review.", exact=False).wait_for()
        page.get_by_text("No external checks recorded yet.").wait_for()
        assert "Passed" in page.locator("#service-results").inner_text()
        page.locator("#scheduled-checks").get_by_text("Failed sample", exact=True).wait_for()
        # The older sample fixture predates Explore. Every page should still
        # have a link, grouped by kind and waiting for its first current check.
        import json
        from pathlib import Path
        activities = json.loads((Path(__file__).resolve().parents[1] / 'data/experiences.json').read_text())
        pages = page.locator('#page-checks')
        expect(pages.locator('li.pending')).to_have_count(len(activities))
        expect(pages.locator('details')).to_have_count(len({a['kind'] for a in activities}))
        assert sorted(pages.locator('li a').evaluate_all('links=>links.map(a=>a.getAttribute("href"))')) == sorted(a['href'] for a in activities)
        search = pages.get_by_label('Find an activity')
        status = pages.get_by_label('Page status')
        trail = pages.get_by_role('combobox', name='Trail', exact=True)
        trail.select_option('trail-dial-up')
        stops = pages.locator('.trail-stops [role=listitem]')
        expect(stops.first).to_contain_text('Old Web Explorer')
        expect(stops.first).to_contain_text('Waiting')
        expect(pages.locator('.trail-stops > a')).to_have_attribute('href','/explore/#trail-dial-up')
        expect(pages.locator('li:visible')).to_have_count(stops.count())
        trail.select_option('outside')
        expect(stops).to_have_count(0)
        outside = pages.locator('li:visible').count()
        trail.select_option('member')
        expect(pages.locator('li:visible')).to_have_count(len(activities)-outside)
        trail.select_option('')
        search.fill('old WEB explorer')
        expect(pages.locator('li:visible a')).to_have_text('Old Web Explorer')
        status.select_option('passed')
        expect(pages.locator('output')).to_contain_text('No pages match')
        status.select_option('pending')
        search.fill(activities[-1]['id'])
        expect(pages.locator('li:visible').get_by_text(activities[-1]['id'], exact=True)).to_have_count(1)
        search.fill('/photolab/')
        expect(pages.locator('li:visible')).to_have_count(sum(a['parent']=='photolab' for a in activities))
        pages.get_by_role('button',name='Clear filters').click()
        expect(search).to_be_focused()
        expect(pages.locator('details[open]')).to_have_count(0)
        scheduled = page.locator("#scheduled-checks")
        assert "Overdue" in scheduled.inner_text() and "1 of 2 checks failed" in scheduled.inner_text()
        assert "HTTP 502" in scheduled.inner_text() and "Failed sample" in scheduled.inner_text()
        scheduled.get_by_text("Recent failures and recoveries",exact=False).click()
        assert "Recovered" in scheduled.inner_text()
        assert not scheduled.locator("img").count()
        assert len(sample_requests) == 2
        samples.clear()
        page.get_by_role("button",name="Check again",exact=True).click()
        scheduled.get_by_text("Scheduled sample results unavailable",exact=False).wait_for()
        assert "Scheduled sample results unavailable" in page.locator("#errors-samples").inner_text()
        assert len(sample_requests) == 3
        assert "1 of 2 checks failed" not in scheduled.inner_text()
        history_urls = []
        def runs(route):
            assert "authorization" not in route.request.headers
            history_urls.append(route.request.url)
            route.fulfill(headers={"Access-Control-Allow-Origin": "*"}, json={
                "total_count": 1, "workflow_runs": [{"name": "Data refresh", "conclusion": "failure",
                "event": "schedule", "created_at": "2026-11-18T00:00:00Z", "html_url": "https://github.com/"}]})
        page.route("https://api.github.com/repos/jsdyer/*/actions/runs?**", runs)
        # The first view joins each saved refresh to its exact public workflow attempt.
        def refresh_runs(route):
            assert "authorization" not in route.request.headers
            route.fulfill(headers=public_headers, json={"workflow_runs": [
                {"id": 731, "run_attempt": 2, "conclusion": "failure", "created_at": "2026-11-19T01:00:00Z"},
                {"id": 700, "run_attempt": 1, "conclusion": "success", "created_at": "2026-11-18T01:00:00Z"}]})
        def refresh_history(route):
            assert "authorization" not in route.request.headers
            route.fulfill(headers=public_headers, json={"version": 1, "runs": [
                {"run_id": "731", "attempt": 2, "checked_at": "2026-11-19T02:00:00Z",
                 "counts": {"changed": 1, "unchanged": 2, "recovered": 0, "unavailable": 0},
                 "checked_by_tool": {"nightfinder": 2, "welllayers": 1},
                 "details": [{"tool": "nightfinder", "label": "Sites", "status": "changed", "fields": {"count": [0, 2]}}]}]})
        page.route("**/actions/workflows/catalogue-freshness.yml/runs?**", refresh_runs)
        page.route("**/catalogue-refresh-log/refresh-history.json", refresh_history)
        page.get_by_role("link", name="Update log").click()
        page.get_by_role("link", name="Run 731, attempt 2", exact=True).wait_for()
        timeline = page.locator("#activity-body .infra-journal")
        assert timeline.locator(".infra-bars button").count() == 2
        timeline.locator(".infra-bars button").first.click()
        assert "Changed · Unrecorded" in timeline.locator(".infra-readout").inner_text()
        timeline.get_by_role("button", name="Inspect attempt").click()
        assert page.evaluate("document.activeElement.textContent.includes('Run 700')")
        page.get_by_label("Refresh results").select_option("attention")
        assert timeline.locator(".infra-bars button").count() == 1
        assert page.get_by_role("link", name="Run 700", exact=True).count() == 0
        page.get_by_text("Inspect 1 check", exact=True).click()
        assert "count 0 → 2" in page.locator("#activity-body").inner_text()
        page.get_by_label("Project", exact=True).select_option("welllayers")
        page.get_by_label("Refresh results").select_option("unchanged")
        assert "Well Layers · 0 changed · 0 recovered · 0 unavailable · 1 unchanged" in page.locator("#activity-body").inner_text()
        page.get_by_label("Project", exact=True).select_option("")
        page.get_by_label("History", exact=True).select_option("runs")
        page.get_by_role("link", name="Data refresh", exact=True).wait_for()
        with page.expect_response(lambda response: "/nightfinder/actions/runs?" in response.url):
            page.get_by_label("Project", exact=True).select_option("nightfinder")
        page.wait_for_function("document.querySelector('#activity-body [role=status]').textContent.startsWith('Page 1')")
        assert any("/nightfinder/actions/runs" in u for u in history_urls)
        def watchdog_runs(route):
            from urllib.parse import parse_qs, urlparse
            assert "authorization" not in route.request.headers
            args = parse_qs(urlparse(route.request.url).query)
            assert args["actor"] == ["jsdyer-coolcode-watchdog[bot]"]
            assert args["event"] == ["workflow_dispatch"]
            route.fulfill(headers=public_headers, json={"total_count":1, "workflow_runs":[
                {"actor":{"login":args["actor"][0]}, "event":"workflow_dispatch", "name":"Example recovery",
                 "created_at":"2026-11-19T12:49:35Z", "conclusion":"success", "html_url":"https://github.com/"}]})
        page.route("**/nightfinder/actions/runs?**",watchdog_runs)
        page.get_by_label("History",exact=True).select_option("watchdog")
        expect(page.locator("#activity-body ol").first).to_contain_text("Watchdog dispatch")
        expect(page.locator("#activity-body")).to_contain_text("private VPS heartbeat")
        page.unroute("**/nightfinder/actions/runs?**",watchdog_runs)
        sources = []
        def receiver(route):
            assert "authorization" not in route.request.headers
            sources.append(route.request.url)
            route.fulfill(headers=public_headers, json={"total_count":0,"workflow_runs":[]})
        page.route("**/actions/workflows/vps-recovery.yml/runs?**",receiver)
        def pass_history(route):
            assert "authorization" not in route.request.headers
            report = {
                "actor":{"login":"jsdyer-coolcode-watchdog[bot]"},"repository":{"full_name":"jsdyer/jsdyer.github.io"},
                "path":".github/workflows/source-pass.yml","id":321,"run_attempt":1,"head_branch":"main",
                "created_at":"2026-12-24T14:29:00Z","event":"workflow_dispatch","status":"completed",
                "conclusion":"success","display_title":"Source pass v1 denied skip skip wait sent skip skip skip skip skip timeout"}
            old = dict(report,id=319,created_at="2026-12-24T02:30:00Z",
                       display_title="Source pass v1 skip skip skip limited wait skip skip skip skip skip skip")
            route.fulfill(headers=public_headers, json={"total_count":2,"workflow_runs":[old,report]})
        page.route("**/actions/workflows/source-pass.yml/runs?**",pass_history)
        page.get_by_label("History",exact=True).select_option("sources")
        expect(page.locator("#activity-body")).to_contain_text("11 without runs · 0 unavailable")
        assert len(set(sources)) == 11
        expect(page.locator("#activity-body")).to_contain_text("4 selected · 1 in cooldown · 1 submitted")
        expect(page.locator("#activity-body")).to_contain_text("Source denied access")
        expect(page.locator("#activity-body")).to_contain_text("Source timed out")
        bike = page.locator("#activity-body li").filter(has_text="Bike Counts")
        expect(bike).to_contain_text("In cooldown · Last attempt 2026-12-24 02:30 UTC · Source rate limit")
        expect(bike.locator('a[href$="/runs/319"]')).to_have_count(1)
        page.get_by_text("Earlier VPS reports", exact=True).click()
        expect(page.locator("#activity-body details").filter(has_text="Earlier VPS reports")).to_contain_text("Bike Counts · Source rate limit")
        page.get_by_role("link", name="Stats & reports", exact=True).first.click()
        genre_table = page.get_by_role("table", name="Usage by catalogue genre · 7 days")
        assert genre_table.get_by_role("link", name="Nightfinder").get_attribute("href") == "/nightfinder/"
        github = page.locator("#github-traffic")
        github_calls = []
        def hub_traffic(route):
            headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization"}
            if route.request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
                return
            assert route.request.headers.get("authorization") == "Bearer test-credential"
            assert "referer" not in route.request.headers
            github_calls.append(route.request.url)
            metric = route.request.url.rsplit("/", 1)[1]
            if metric == "referrers":
                route.fulfill(headers=headers, json=[{"referrer":"Google","count":5},
                    {"referrer":"mail.demosite.ca","count":4},{"referrer":"tiny.ca","count":2}])
            else:
                assert metric in {"views","clones"}
                route.fulfill(headers=headers, json={"count":12, "uniques":4, metric:[
                    {"timestamp":"2026-11-16T00:00:00Z","count":5,"uniques":2},
                    {"timestamp":"2026-11-17T00:00:00Z","count":7,"uniques":3}]})
        page.route("https://api.github.com/repos/jsdyer/jsdyer.github.io/traffic/**",hub_traffic)
        page.get_by_role("link", name="GitHub traffic", exact=True).click()
        expect(github.get_by_label("Comparison tool")).to_have_value("jsdyer.github.io")
        assert github.get_by_role("link").get_attribute("href") == "https://github.com/jsdyer/jsdyer.github.io/graphs/traffic"
        assert not github_calls
        github.get_by_role("button", name="Load GitHub traffic").click()
        chart = github.locator(".infra-chart")
        chart.get_by_role("combobox").select_option(label="Unique cloners")
        expect(chart.locator(".infra-readout")).to_contain_text("Unique cloners · 3")
        chart.locator(".infra-bars button").last.press("ArrowLeft")
        expect(chart.locator(".infra-readout")).to_contain_text("Unique cloners · 2")
        assert len(github_calls) == 2
        github.get_by_role("button", name="Load GitHub referrers").click()
        referrals = github.get_by_role("table", name="Sources of GitHub repository views")
        expect(referrals).to_contain_text("Google")
        expect(referrals).to_contain_text("demosite.ca")
        expect(referrals).not_to_contain_text("mail.")
        expect(referrals).not_to_contain_text("tiny.ca")
        assert len(github_calls) == 3
        page.get_by_label("Comparison tool", exact=True).select_option("nightfinder")
        expect(referrals).to_have_count(0)
        assert github.get_by_role("link").get_attribute("href") == "https://github.com/jsdyer/nightfinder/graphs/traffic"
        def repo_traffic(route):
            headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization"}
            if route.request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
            else:
                assert route.request.headers.get("authorization") == "Bearer test-credential"
                if route.request.url.endswith("/views"):
                    route.fulfill(headers=headers, json={"count": 17, "uniques": 6})
                else:
                    route.fulfill(status=403, headers=headers, json={})
        page.route("https://api.github.com/repos/jsdyer/nightfinder/traffic/*", repo_traffic)
        page.get_by_role("button", name="Load GitHub traffic").click()
        repo_table = page.get_by_role("table", name="GitHub repository traffic · last 14 days")
        assert "17" in repo_table.inner_text()
        assert "Unavailable" in repo_table.inner_text()
        page.get_by_label("Comparison tool", exact=True).select_option("rack-recipes")
        assert repo_table.count() == 0
        page.get_by_text("Counts cover the entire shared site repository.", exact=False).wait_for()
        page.get_by_label("Find a tool").fill("nightfinder")
        traffic = page.get_by_role("table", name="Recorded tool pageviews")
        assert "75%" in traffic.inner_text()
        link = traffic.get_by_role("link", name="Nightfinder")
        assert link.get_attribute("href") == "/nightfinder/"
        assert link.get_attribute("target") == "_blank"
        assert "noreferrer" in link.get_attribute("rel")
        # Keep the report, selected filter and session in place while checking a tool.
        page.context.route(url + "/nightfinder/", lambda route: route.fulfill(
            content_type="text/html", body="<title>Nightfinder</title>"))
        with page.expect_popup() as opened:
            link.click()
        tab = opened.value
        tab.wait_for_load_state()
        assert tab.url == url + "/nightfinder/"
        assert tab.evaluate("!window.opener && !document.referrer")
        tab.close()
        assert page.get_by_label("Find a tool").input_value() == "nightfinder"
        assert page.get_by_text("10 recorded pageviews in this period.", exact=False).is_visible()
        comparison = page.locator("#counter-check")
        expect(comparison).to_contain_text("2 filtered opens since 2026-11-19 UTC")
        expect(comparison).to_contain_text("4 original eligible opens − 2 excluded = 2 after checks")
        expect(comparison).to_contain_text("Short bursts · Tools 1 · Site pages 0")
        expect(comparison).to_contain_text("Distributed crawls · Tools 0 · Site pages 1")
        expect(comparison).to_contain_text("Reviewed 2026-11-19 06:00:00 UTC")
        expect(comparison).to_contain_text("The VPS normally reviews opens every 15 minutes.")
        expect(comparison).to_contain_text("D1-only reviews run hourly")
        expect(comparison.get_by_text("4 filtered pageviews since 2026-11-19 UTC", exact=False)).to_be_visible()
        expect(comparison.get_by_text("28 recorded pageviews since 2026-10-01 UTC", exact=False)).to_be_visible()
        comparison.locator("summary").click()
        expect(comparison.get_by_text("18 tool views + 12 site page views = 30", exact=False)).to_be_visible()
        expect(comparison.get_by_text("2 lower than the lifetime report", exact=False)).to_be_visible()
        comparison.locator("summary").click()
        site = page.locator(".site-traffic")
        summary = site.locator("summary")
        expect(summary).to_contain_text("Homepage 3 · The Feed 0 · Field Notes 2 · Page unknown 1")
        summary.click()
        expect(site.locator("tbody tr")).to_have_count(3)
        expect(site).to_contain_text("No page ID saved · 1")
        ids = list(page.request.get(url + "/assets/site-pages.json").json())
        checks = []
        def registry(route):
            assert route.request.method == "GET"
            assert "authorization" not in route.request.headers and "referer" not in route.request.headers
            state = ["ready", "unavailable", "stale", "ready"][len(checks)]
            checks.append(state)
            route.fulfill(headers=public_headers, json={"schema":"coolcode.page-registry.v1",
                "state":state, "page_ids":ids if len(checks) < 4 else ids[1:]})
        page.route("https://collector.test/registry/pages", registry)
        for message in ("current page IDs", "cannot load the page list", "last valid copy", "different page lists"):
            site.get_by_role("button", name="Check page counting now").click()
            expect(site).to_contain_text(message)
        assert len(checks) == 4
        expect(site.get_by_role("link", name="Homepage", exact=True)).to_have_attribute("href", "/")
        site.get_by_label("Section", exact=True).select_option("Field Notes")
        expect(site.locator("tbody tr")).to_have_count(1)
        expect(site.locator("tbody")).to_contain_text("33.3%")
        expect(site.locator("tbody a")).to_have_attribute("href", "/field-notes/checking-langley-permits/")
        site.get_by_label("Find a site page").fill("nothing-matches")
        expect(site).to_contain_text("No matching pages")
        site.get_by_label("Find a site page").fill("")
        site.get_by_label("Include", exact=True).select_option("all")
        assert site.locator("tbody tr").count() > 10
        summary.click()
        page.get_by_text("Daily pageviews ·", exact=False).click()
        assert page.locator("#statistics meter").evaluate_all("(bars) => bars.map(b => b.value)") == [0]*6 + [10]
        page.get_by_text("See individual featured cards").click()
        cards = page.get_by_role("table", name="Featured tool performance")
        assert "25%" in cards.inner_text()
        assert cards.get_by_role("link", name="Nightfinder").get_attribute("href") == "/nightfinder/"
        page.get_by_label("Reporting period").select_option("28")
        page.wait_for_function("document.querySelectorAll('#statistics meter').length === 28")
        expect(summary_period).to_contain_text("All recorded views · 28 days")
        assert page.get_by_label("Find a tool").input_value() == "nightfinder"
        page.get_by_label("Find a tool").fill("")
        from traffic_browser import check_periods
        check_periods(page)
        # The overview follows the applied filter, including partial coverage.
        traffic_filter = page.get_by_role("combobox", name="Traffic filter", exact=True)
        traffic_filter.select_option("clear")
        expect(summary_period).to_contain_text("Detected automation excluded · 7 days · partial")
        expect(summary_counts).to_have_text(["1", "1", "0"])
        traffic_state = "unmeasured"
        traffic_filter.select_option("all")
        expect(summary_period).to_contain_text("No measurements")
        expect(summary_counts).to_have_count(0)
        refresh = page.get_by_role("button", name="Refresh reports", exact=True)
        traffic_state = "down"
        refresh.click()
        expect(summary_period).to_contain_text("Traffic unavailable")
        expect(summary_counts).to_have_count(0)
        traffic_state = "ok"
        refresh.click()
        expect(summary_counts).to_have_text(["10", "4", "6"])
        # Publishing uses the same session. GitHub can decline writes for a read-only key.
        import base64
        config = (Path(__file__).resolve().parents[1] / "data/featured.json").read_bytes()
        writes = []

        def github(route):
            headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, PUT, OPTIONS",
                       "Access-Control-Allow-Headers": "Authorization, Content-Type, X-GitHub-Api-Version"}
            if route.request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
            elif route.request.method == "GET":
                route.fulfill(json={"sha": "test", "content": base64.b64encode(config).decode()}, headers=headers)
            else:
                writes.append(route.request.headers.get("authorization"))
                route.fulfill(status=403, json={}, headers=headers)

        page.route("https://api.github.com/repos/jsdyer/jsdyer.github.io/contents/data/featured.json*", github)
        page.get_by_role("link", name="V1 featured tools", exact=True).click()
        mode = page.locator("#mode")
        mode.select_option("ab" if mode.input_value() == "fixed" else "fixed")
        page.get_by_role("button", name="Publish featured tools").click()
        page.get_by_text("GitHub declined publishing.", exact=False).wait_for()
        assert writes == ["Bearer test-credential"]
        assert not any("/admin/homepage" in path for path in requests)
        from admin_homepage_browser import exercise_homepage
        exercise_homepage(page)
        page.get_by_role("link", name="Stats & reports", exact=True).first.click()
        def latest(route):
            assert not route.request.headers.get("authorization")
            rows = route.fetch().json()
            rows.append(dict(id="fresh-tool",title="Fresh Tool",access="browser",url="/fresh-tool/",
                             source="https://github.com/jsdyer/fresh-tool",genre=rows[0]["genre"]))
            route.fulfill(json=rows)
        new_tool = True
        page.route("**/assets/tool-catalog.json",latest)
        for attempt in range(2):
            inbox_down = attempt == 0
            page.get_by_role("button", name="Refresh reports", exact=True).click()
            expect(page.locator("#feedback")).to_contain_text(
                "Visitor reports are unavailable" if inbox_down else "No issue reports returned.")
            expect(page.locator('#statistics a[href="/fresh-tool/"]').first).to_have_text("Fresh Tool")
            # This fixture adds a tool without changing the report's total.
            expect(summary_period).to_contain_text("Totals disagree")
            expect(summary_counts).to_have_count(0)
            page.route("**/assets/tool-catalog.json",lambda route:route.fulfill(status=503))
        new_tool = False
        page.unroute("**/assets/tool-catalog.json")
        page.get_by_role("button", name="Lock admin").click()
        assert key.is_visible() and page.locator("#lineup").count() == 0
        key.fill("test-credential")
        unlock.click()
        page.get_by_text("Private reports loaded.").wait_for(state="attached")
        page.reload()
        assert key.is_visible() and key.input_value() == ""
        assert page.locator("meter").count() == 0
        page.goto(url + "/admin/#main-home")
        key.fill("test-credential")
        unlock.click()
        expect_v2 = page.locator("#v2-opening-0")
        expect_v2.wait_for()
        assert expect_v2.input_value() == "shopfronts"
        assert page.locator("#v2-panel").get_attribute("open") is not None
        page.get_by_role("button", name="Lock admin").click()
        page.goto(url + "/admin/#homepage")
        key.fill("test-credential")
        unlock.click()
        page.locator("#home-current").get_by_text("Voting is closed.",exact=False).wait_for()
        assert page.locator("#homepage-panel").get_attribute("open") is not None
        page.get_by_role("button", name="Lock admin").click()
        page.goto(url + "/admin/#errors")
        key.fill("test-credential")
        unlock.click()
        page.get_by_text("Please sign in again.",exact=True).wait_for()
        assert key.is_visible() and page.locator("#errors-list").count() == 0
    finally:
        page.close()
