"""Visit a legacy tool through the production origin while serving its assets offline."""


import json


def check_tool_commitments(browser, built):
    context = browser.new_context(viewport={"width": 360, "height": 800})
    context.add_init_script("Object.defineProperty(navigator, 'globalPrivacyControl', {get: () => true})")
    page = context.new_page()
    requests = []

    def deliver(route):
        path = route.request.url.removeprefix("https://coolcode.ca")
        requests.append(path)
        if path in ("/v1/", "/directory/"):
            return route.fulfill(path=built / path.lstrip("/") / "index.html", content_type="text/html")
        if path == "/facts/discovery.json":
            assert "referer" not in route.request.headers
            return route.fulfill(path=built / path.lstrip("/"), content_type="application/json")
        if path in ("/assets/examples/bankrates.json", "/assets/examples/surplus-crown.json"):
            assert "referer" not in route.request.headers
            return route.fulfill(path=built / path.lstrip("/"), content_type="application/json")
        if path in ("/assets/tool-finder.css", "/assets/tool-finder-index.js"):
            assert "referer" not in route.request.headers
            return route.fulfill(path=built / path.lstrip("/"))
        if path.split("?")[0] in ("/assets/catalogue-marks.css", "/assets/catalogue-marks.webp"):
            return route.fulfill(path=built / path.split("?")[0].lstrip("/"))
        if path == "/assets/tool-layout.js":
            return route.fulfill(path=built / "assets/tool-layout.js", content_type="text/javascript")
        if path == "/assets/tool-layout.css":
            return route.fulfill(path=built / "assets/tool-layout.css", content_type="text/css")
        if path == "/assets/tool-metrics.js":
            return route.fulfill(path=built / "assets/tool-metrics.js", content_type="text/javascript")
        if path in ("/assets/tool-marks/surplus-crown.svg", "/assets/browser-icons/bankrates.svg"):
            assert "referer" not in route.request.headers
            return route.fulfill(path=built / path.lstrip("/"), content_type="image/svg+xml")
        if path in ("/surplus-crown/record/", "/surplus-crown/custom/"):
            icon = '<link rel="icon" href="own.svg">' if "custom" in path else ""
            return route.fulfill(body=icon + '<script src="/assets/tool-layout.js"></script><h1>Record</h1>',
                                 content_type="text/html")
        if path == "/archive-shelf/":
            return route.fulfill(path=built / "archive-shelf/index.html", content_type="text/html")
        if path == "/datadrawer/":
            return route.fulfill(body='<script src="/assets/tool-metrics.js"></script>'
                                 '<main data-no-coolcode-discovery><h1>Charts</h1></main>',
                                 content_type="text/html")
        if path == "/bankrates/?saved=1":
            return route.fulfill(body='<script src="/assets/tool-metrics.js"></script><h1>Saved</h1>', content_type="text/html")
        if path in ("/bankrates/", "/bankrates/example/", "/report/", "/sunledger/", "/sunledger/cities/", "/granttrail/", "/surplus-crown/"):
            return route.fulfill(body=(
                '<!doctype html><meta charset="utf-8"><script src="/assets/tool-metrics.js"></script>'
                '<script>if(location.pathname==="/bankrates/")history.replaceState(null,"","?default=1")</script>'
                '<h1>Example</h1><p>Look up a record.</p><button>Look up</button>'
            ), content_type="text/html")
        route.abort()

    page.route("**/*", deliver)
    for path in ("/bankrates/", "/bankrates/example/", "/archive-shelf/", "/report/"):
        requests.clear()
        page.goto("https://coolcode.ca" + path)
        notice = page.locator("[data-coolcode-commitments]")
        if path == "/report/":
            assert notice.count() == 0
        else:
            assert notice.count() == 1 and notice.is_visible()
            assert notice.inner_text() == "No CoolCode account · No ads · How CoolCode works", (path, notice.inner_text())
            assert notice.get_by_role("link").get_attribute("href") == "/about/#our-commitments"
        assert "/metrics/bridge.html" not in requests
        assert not any("sentry.io" in request for request in requests)
        if path.startswith("/bankrates/"):
            assert page.evaluate("""() => {
                const y = selector => document.querySelector(selector).getBoundingClientRect().top;
                return y('cc-finder') < y('button') && y('button') < y('cc-notice')
                    && y('button') < y('cc-discovery');
            }""")
            date_link = page.locator('cc-notice a[href="/updates/#bankrates"]')
            if path == "/bankrates/":
                assert date_link.is_visible()
            else:
                assert not date_link.count(), "A tool date must not look like a record update"
            expected = {path, "/assets/tool-metrics.js", "/assets/tool-layout.css", "/assets/tool-finder.css"}
            example = page.locator('cc-notice .examples a')
            if path == "/bankrates/":
                expected.add("/assets/examples/bankrates.json")
                example.wait_for()
                first = example.get_attribute("href")
                assert first.startswith("https://coolcode.ca/bankrates/")
                page.get_by_role("button", name="Next example").press("Enter")
                assert example.get_attribute("href") != first
            else:
                assert not example.count()
            expected.add("/assets/browser-icons/bankrates.svg")
            assert page.locator("link[rel=icon]").get_attribute("href") == "/assets/browser-icons/bankrates.svg"
            assert set(requests) == expected
        strip = page.locator("cc-discovery")
        if path == "/report/":
            assert not strip.count() and not page.locator("cc-links").count()
            continue
        assert strip.is_visible()
        assert page.locator('cc-links a[href="/directory/"]').is_visible()
        card = strip.locator(".fact")
        before = card.get_attribute("href")
        topic = card.locator("strong").inner_text() if "/facts/" in before else "Try this"
        button = "Another fact" if "/facts/" in before else "Shuffle question and facts"
        assert "/facts/discovery.json" not in requests
        with page.expect_response("https://coolcode.ca/facts/discovery.json"):
            strip.get_by_role("button", name=button).press("Enter")
        assert card.get_attribute("href") != before
        assert card.locator("strong").inner_text() != topic
        feed = json.loads((built / "facts/discovery.json").read_text())
        assert any(card.get_attribute("href") == "https://coolcode.ca" + row["href"]
                   and row["fact"] in card.inner_text() for row in feed)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        strip.get_by_role("button", name="Hide this fact").click()
        assert not card.count() and notice.is_visible()
        if path == "/archive-shelf/":
            assert page.locator('cc-links a[href="/facts/try/broadband/"]').is_visible()
            assert page.locator('cc-links a[href="/facts/broadband/"]').is_visible()
        assert not strip.count()
    requests.clear()
    page.goto("https://coolcode.ca/datadrawer/")
    page.locator("cc-finder").wait_for()
    assert page.locator("cc-links").is_visible()
    assert page.locator("cc-notice").is_visible()
    assert page.locator("cc-discovery .fact").is_visible()
    assert "/assets/examples/datadrawer.json" not in requests
    assert page.evaluate("typeof window.coolcodeSuggestionEvent === 'undefined'")
    requests.clear()
    page.goto("https://coolcode.ca/bankrates/?saved=1")
    assert page.locator('cc-notice').is_visible()
    assert "/assets/examples/bankrates.json" not in requests
    assert page.locator("cc-discovery strong.brand").inner_text() == "Try this"
    page.goto("https://coolcode.ca/surplus-crown/")
    assert page.locator('cc-links a[href="/federal-property-atlas/compare/"]').is_visible()
    questions = page.locator("cc-notice .question")
    answer = questions.filter(has_text="Does a federal property listing")
    answer.locator("summary").press("Enter")
    assert answer.locator('a[href="/facts/questions/federal-property-for-sale/"]').is_visible()
    answer.locator("summary").press("Space")
    prompt = questions.filter(has_text="How many records on the federal housing land list")
    prompt.locator("summary").press("Enter")
    assert "Ontario" in prompt.locator("p").inner_text()
    assert prompt.locator("a").get_attribute("href").endswith("/facts/land-listings/#land-listings-ontario")
    prompt.locator("summary").press("Space")
    assert not prompt.locator("p").is_visible()
    mark = "/assets/tool-marks/surplus-crown.svg"
    assert page.locator('link[rel=icon]').get_attribute("href") == mark
    assert page.locator("h1 img").evaluate("img => img.naturalWidth > 0")
    assert page.locator("cc-discovery").evaluate("el => getComputedStyle(el).getPropertyValue('--cc-ink')")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto("https://coolcode.ca/surplus-crown/record/")
    assert page.locator('link[rel=icon]').get_attribute("href") == mark
    assert not page.locator("h1 img").count()
    finder = page.locator("cc-finder")
    assert finder.locator('a[href="/surplus-crown/"]').is_visible()
    toggle = finder.locator('button[aria-controls="catalogue"]')
    assert not finder.locator("input").is_visible()
    assert finder.bounding_box()["height"] <= 45
    toggle.press("Enter")
    assert finder.locator("input").evaluate("el => el.matches(':focus')")
    assert finder.locator('a[href="/connections/#tool=surplus-crown"]').is_visible()
    cards = page.locator('cc-links .next-tools div + div a')
    assert 1 <= cards.count() <= 3
    for a in cards.all():
        href = a.get_attribute("href")
        assert href.startswith("/") and href.endswith("/") and href.count("/") == 2
        assert a.get_attribute("referrerpolicy") == "no-referrer"
        assert a.locator("strong").inner_text() and a.locator("span").inner_text()
    query = finder.get_by_role("searchbox")
    query.focus()
    picks = finder.locator('li a[data-finder-kind=tool]')
    assert finder.locator('a[href="/#directory"]').is_visible()
    assert picks.count() == 5
    initial = picks.evaluate_all("links => links.map(a => a.dataset.finderTool)")
    assert len(set(initial)) == 5 and "surplus-crown" not in initial
    assert "federal-property-atlas" in initial
    assert finder.locator("li .hint").count() == 5
    query.fill("charityflwos")
    hit = finder.locator("li a").first
    hit.wait_for()
    assert hit.get_attribute("href").endswith("/charityflows/")
    page.wait_for_function("""() => {
        const a = document.querySelector('cc-finder').shadowRoot.querySelector('li a');
        return a && getComputedStyle(a, '::before').backgroundImage.includes('catalogue-marks.webp');
    }""")
    assert "grants" in hit.locator(".hint").inner_text()
    query.fill("charity groups")
    assert hit.get_attribute("href").endswith("/charityflows/groups/reports/")
    assert hit.get_attribute("data-finder-kind") == "record"
    assert hit.get_attribute("data-finder-tool") == "charityflows"
    preview = finder.locator(".finder-preview")
    assert preview.is_visible() and preview.get_attribute("data-finder-tool") == "charityflows"
    query.fill("")
    assert not preview.is_visible()
    assert picks.evaluate_all("links => links.map(a => a.dataset.finderTool)") == initial
    query.press("ArrowDown")
    assert hit.evaluate("a => a.matches(':focus')")
    hit.press("Escape")
    assert not hit.is_visible()
    for term, destination in (
        ("Switchboard", "/v1/#switchboard"),
        ("which ATIP tool", "/governmentmemory/#which-tool"),
        ("all airports", "/terminalpulse/?airports=all#traffic"),
        ("TELUS vs Bell", "/asn-canada/?network=852&compare=577#footprint"),
        ("airbag recalls", "/recallradar/?group=issue&trend=Airbag#trends"),
    ):
        query.fill(term)
        assert hit.get_attribute("href").endswith(destination), term
    query.fill("K-root")
    assert hit.get_attribute("href").endswith("/anycastcompass/")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert requests.count("/assets/tool-finder-index.js") == 1
    query.press("Escape")
    query.press("Escape")
    assert toggle.get_attribute("aria-expanded") == "false"
    assert toggle.evaluate("b => b.matches(':focus')")
    page.goto("https://coolcode.ca/surplus-crown/custom/")
    assert page.locator('link[rel=icon]').get_attribute("href") == "own.svg"
    page.goto("https://coolcode.ca/granttrail/")
    guide = page.locator('cc-links a[href="/connections/charity-funding/"]')
    assert guide.is_visible()
    page.get_by_role("button", name="Dismiss question").click()
    assert guide.is_visible()
    page.goto("https://coolcode.ca/sunledger/")
    expect_story = 'cc-links a[href="/facts/try/sunlight/"]'
    assert page.locator(expect_story).is_visible()
    page.goto("https://coolcode.ca/sunledger/cities/")
    assert not page.locator(expect_story).count()
    for path in ("/v1/", "/directory/"):
        requests.clear()
        page.goto("https://coolcode.ca" + path)
        assert page.locator("cc-discovery .fact").is_visible()
        assert not page.locator("cc-links").count()
        assert "/metrics/bridge.html" not in requests
        if path == "/directory/":
            assert "/assets/tool-metrics.js" not in requests
    check_related_question(context, deliver)
    context.close()

    # Install-only search results need a real, unique destination even when
    # the reader opens the classic catalogue without JavaScript.
    classic = browser.new_page(java_script_enabled=False)
    try:
        classic.route("**/*", deliver)
        classic.goto("https://coolcode.ca/v1/#switchboard")
        assert classic.locator("#switchboard:target").count() == 1
        rows = json.loads((built / "assets/tool-finder.json").read_text())
        for href, _, group, *_ in rows:
            if group == "Installable tool":
                assert href.startswith("/v1/#"), href
                assert classic.locator(href.removeprefix("/v1/")).count() == 1, href
    finally:
        classic.close()


def check_related_question(context, deliver):
    """Exercise the optional hook without enabling a real counter or making live requests."""
    page = context.new_page()
    page.set_viewport_size({"width": 320, "height": 720})
    page.route("**/*", deliver)
    page.route("https://coolcode.ca/robotwatch/**", lambda route: route.fulfill(
        body='<!doctype html><script defer src="/assets/tool-layout.js"></script>'
             '<main data-no-coolcode-discovery><h1>Robot Watch</h1></main>'
             '<div style="margin-top:1200px" data-coolcode-header></div>',
        content_type="text/html"))
    page.add_init_script("""window.events = [];
        window.coolcodeSuggestionEvent = event => events.push(event);""")
    for suffix in ("#requests", "?case=saved", "?case=saved#replay", "libraries/"):
        url = "https://coolcode.ca/robotwatch/" + suffix
        page.goto(url)
        page.locator("cc-finder").wait_for()
        assert page.url == url
        assert page.locator("cc-discovery").count() == 1
        assert page.locator("cc-discovery .fact").get_attribute("href") == "https://coolcode.ca/radarscope/"
        assert not page.locator("cc-notice .examples").count()
        assert page.evaluate("events") == []

    page.goto("https://coolcode.ca/robotwatch/")
    strip = page.locator("cc-discovery")
    link = strip.locator(".fact")
    link.wait_for()
    assert link.get_attribute("href") == "https://coolcode.ca/radarscope/"
    assert link.get_attribute("referrerpolicy") == "no-referrer"
    assert page.evaluate("events") == []
    link.scroll_into_view_if_needed()
    page.wait_for_function("events.length === 1")
    shown = dict(type="suggestion", tool="robotwatch", kind="show", target="radarscope")
    assert page.evaluate("events") == [shown]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    link.evaluate("""a => {
        a.addEventListener('click', event => event.preventDefault());
        a.click();
    }""")
    assert page.evaluate("events") == [shown]
    shuffle = strip.get_by_role("button", name="Shuffle question and facts")
    for _ in range(3):
        shuffle.press("Enter")
        assert "/facts/" in link.get_attribute("href")
        link.press("Enter")
    shuffle.press("Enter")
    assert link.get_attribute("href") == "https://coolcode.ca/radarscope/"
    assert page.evaluate("events") == [shown]
    link.press("Enter")
    link.click()
    assert page.evaluate("events") == [shown, dict(shown, kind="follow")]
    strip.get_by_role("button", name="Dismiss question").press("Enter")
    assert not strip.count()
    assert page.evaluate("document.activeElement === document.querySelector('main')")
    assert page.locator("cc-finder").is_visible()
    page.close()


def check_page_views(browser, built):
    """Replay the real production-origin bridge offline. Never write test counts."""
    from hashlib import sha256
    from urllib.parse import urlsplit

    context = browser.new_context()
    events = []
    requested = []
    origin = "https://coolcode.ca"
    response_status = 204
    waiting = []

    def serve(route):
        request = route.request
        url = urlsplit(request.url)
        requested.append(url.path)
        if request.method == "POST":
            assert url.path == "/event" and "referer" not in request.headers
            events.append(request.post_data_json)
            if response_status is None:
                waiting.append(route)
                return
            headers = {"Access-Control-Allow-Origin": origin}
            if events[-1].get("searchSource"):
                headers["Access-Control-Expose-Headers"] = "X-CoolCode-Referral"
                headers["X-CoolCode-Referral"] = "2026-12-29|" + events[-1]["searchSource"] + "|" + "a" * 24
            route.fulfill(status=response_status, headers=headers)
            return
        if url.netloc != "coolcode.ca":
            route.abort()
            return
        path = built / url.path.lstrip("/")
        if path.is_dir():
            path /= "index.html"
        if path.is_file():
            route.fulfill(path=path)
        else:
            route.abort()

    def automated_view(tool, nav="navigate"):
        return {"type":"pageview", "tool":tool, "automated":True, "nav":nav,
                "via":"reload" if nav == "reload" else "unknown", **({"ai":"none"} if nav=="navigate" else {})}

    context.route("**/*", serve)
    try:
        # A real script error during parsing, before the bridge can be ready.
        diagnostic = context.new_page()
        outgoing = []
        diagnostic.on("request", lambda request: outgoing.append(request.url))
        tool_url = origin + "/headlinevault/daily/?q=private"
        diagnostic.route(tool_url, lambda route: route.fulfill(content_type="text/html", body=(
            '<!doctype html><script src="/assets/tool-metrics.js"></script>'
            '<script src="/headlinevault/app.mjs?key=hidden"></script><main data-no-coolcode-discovery><h1>Test</h1></main>')))
        diagnostic.route(origin + "/headlinevault/app.mjs?key=hidden", lambda route: route.fulfill(
            content_type="text/javascript", body='throw new TypeError("private input");'))
        diagnostic.route(origin + "/headlinevault/main.js", lambda route: route.fulfill(
            content_type="text/javascript", body='Promise.reject(new Error("private rejection"));'))
        for enabled in (True, False):
            diagnostic.goto(origin + "/about/#browser-errors", wait_until="networkidle")
            diagnostic.get_by_role("button", name=("Enable" if enabled else "Disable") + " for this tab").click()
            events.clear()
            diagnostic.goto(tool_url, wait_until="networkidle")
            assert [e["type"] for e in events] == (["pageview", "browser-error"] if enabled else ["pageview"]), events
            if enabled:
                problem = events[1]
                assert 0 < problem["column"] <= 1000000
                assert problem == dict(type="browser-error", tool="headlinevault", kind="TypeError", source="app.mjs",
                                       line=1, column=problem["column"], via="error", consent=True, automated=True)
                # Revoke while a rejected promise report is waiting to retry.
                response_status = 503
                with diagnostic.expect_response(lambda r: r.status == 503 and r.url.endswith("/event")):
                    diagnostic.add_script_tag(url=origin + "/headlinevault/main.js")
                diagnostic.evaluate("sessionStorage.removeItem('coolcode:vps-diagnostics-consent')")
                response_status = 204
                # Wait past the 750–1,250 ms retry window in the frame.
                diagnostic.wait_for_timeout(1500)
                assert len(events) == 3 and events[2]["via"] == "rejection", events
                assert "private" not in json.dumps(events)
                # Restore the choice to test the visible Disable button next.
                diagnostic.evaluate("sessionStorage.setItem('coolcode:vps-diagnostics-consent', 'enabled')")
        assert not any("sentry.io" in url or "/event-backup" in url for url in outgoing)
        diagnostic.close()

        # A speculative load may never activate. Exercise both bundles offline.
        for include in ("tool-metrics.js", "page-views.js"):
            speculative = context.new_page()
            speculative.add_init_script("Object.defineProperty(document, 'prerendering', {value:true,configurable:true})")
            speculative.route(origin + "/ix-ledger/", lambda route: route.fulfill(
                content_type="text/html", body=f'<script defer src="/assets/{include}"></script>'))
            events.clear()
            speculative.goto(origin + "/ix-ledger/")
            assert not events and not speculative.locator('iframe[src="/metrics/bridge.html?v=direct-5"]').count()
            with speculative.expect_response("**/event"):
                speculative.evaluate("""() => {
                    Object.defineProperty(document, 'prerendering', {value:false});
                    document.dispatchEvent(new Event('prerenderingchange'));
                    document.dispatchEvent(new Event('prerenderingchange'));
                }""")
            assert events == [automated_view("ix-ledger")]
            speculative.close()
        page = context.new_page()
        for path, expected in [
            ("/", "site"), ("/v1/", "site"), ("/about/", "site"), ("/facts/", "site"),
            ("/field-notes/checking-langley-permits/", "site"), ("/news/", "site"),
            ("/updates/", "site"), ("/connections/", "site"),
            ("/archive-shelf/records/internet-activities-2003/", "archive-shelf"),
            ("/packet-detour/canadian-k-root-routes/", "packet-detour"),
        ]:
            events.clear()
            with page.expect_response("**/event"):
                page.goto(origin + path + "?q=private#example")
            # An accidental duplicate include cannot count the same document twice.
            page.add_script_tag(url=origin + "/assets/page-views.js")
            assert page.locator('iframe[src="/metrics/bridge.html?v=direct-5"]').count() == 1
            payload = automated_view(expected)
            if expected == "site":
                # The news archive keeps the counter assigned before its URL changed.
                payload["page"] = "4d90f9eae384bff7" if path == "/news/" else sha256(path.encode()).hexdigest()[:16]
            assert [e for e in events if e["type"] == "pageview"] == [payload], (path, events)
            if path == "/v1/":
                page.locator("[data-featured-grid]").scroll_into_view_if_needed()
                page.wait_for_function("document.querySelector('[data-featured-grid]').dataset.metricsBound === 'true'")
                page.locator("[data-featured-card]").first.scroll_into_view_if_needed()
                with page.expect_response(lambda r: r.request.method == "POST" and r.request.post_data_json["type"] == "click"):
                    page.locator("[data-featured-tool]").first.evaluate(
                        """el => { el.addEventListener('click', e => e.preventDefault(), {once:true}); el.click(); }""")
                assert any(e["type"] == "impression" for e in events)
        events.clear()
        with page.expect_response("**/event"):
            page.reload()
        assert events == [automated_view("packet-detour", "reload")], events
        # Reproduce IX Ledger's same-document switch. The bridge sees only the
        # tool ID on each load, even when reloading a shared filtered address.
        events.clear()
        page.route("**/ix-ledger/?*", lambda route: route.fulfill(content_type="text/html",
                   body='<h1>IX Ledger</h1><script defer src="/assets/tool-metrics.js"></script>'))
        start = origin + "/ix-ledger/?network=Rogers&from=2018-11-01&to=2026-12-01#network"
        with page.expect_response("**/event"):
            page.goto(start)
        target = start.replace("Rogers", "Microsoft")
        length = page.evaluate("history.length")
        page.evaluate("url => history.replaceState(null, '', url)", target)
        assert page.url == target and page.evaluate("history.length") == length
        assert events == [automated_view("ix-ledger")]
        with page.expect_response("**/event"):
            page.reload()
        assert events == [automated_view("ix-ledger"), automated_view("ix-ledger", "reload")]
        # Test the real combined loader and its counter frame against the
        # intercepted endpoint. A question click must never count as a tool action.
        landing = origin + "/postmarkplaces/"
        prompt = context.new_page()
        prompt.add_init_script("Object.defineProperty(navigator, 'webdriver', {value:false})")
        prompt.route(landing, lambda route: route.fulfill(content_type="text/html",
                     body='<script defer src="/assets/tool-metrics.js"></script><main><h1>Post offices</h1></main>'))
        events.clear()
        def question_event(kind):
            return lambda r: r.request.method == "POST" and r.request.post_data_json.get("kind") == kind

        with prompt.expect_response(question_event("show")):
            prompt.goto(landing)
        question = prompt.locator("cc-discovery .fact")
        assert question.get_attribute("href") == origin + "/collectorcatalogue/stampshelf/#post=100&view=play"
        assert not prompt.locator("cc-discovery .announcement").count()
        question.evaluate("a => a.addEventListener('click', e => e.preventDefault())")
        with prompt.expect_response(question_event("follow")):
            question.press("Enter")
        question.click()
        assert [event for event in events if event["type"] == "suggestion"] == [
            dict(type="suggestion", tool="postmarkplaces", target="collectorcatalogue", nav="navigate", kind=kind)
            for kind in ("show", "follow")]
        assert [event for event in events if event["type"] == "pageview"] == [
            dict(type="pageview", tool="postmarkplaces", nav="navigate", via="unknown", ai="none",
                 visitDay="first", journey="start")]
        assert not any(event["type"] in ("tool-action", "tool-activity") for event in events)
        prompt.close()
        # Town Heritage is now a public project and keeps its existing measurement ID.
        events.clear()
        url = origin + "/townheritage/"
        page.route(url, lambda route: route.fulfill(content_type="text/html", body='<script defer src="/assets/page-views.js"></script>'))
        with page.expect_response("**/event"):
            page.goto(url)
        assert events == [automated_view("townheritage")], events
        page.keyboard.press("a")
        page.mouse.click(40, 40)
        assert events == [automated_view("townheritage")], events
        # In this fully intercepted fixture, simulate a browser without automation
        # and verify that two different inputs produce just one content-free signal.
        tool = context.new_page()
        tool.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {value:false});
            const listen = window.addEventListener;
            window.addEventListener = function(type, fn, opts) {
                if (type === 'pointerdown' && opts?.signal) window.observing = opts.signal;
                return listen.call(this, type, fn, opts);
            };
        """)
        tool.route(url, lambda r: r.fulfill(content_type="text/html",
                   body='<script defer src="/assets/page-views.js"></script><input>'))
        for first in ("pointerdown", "keydown"):
            events.clear()
            with tool.expect_response("**/event"):
                tool.goto(url)
            tool.wait_for_function("!!window.observing")
            initial = {"type":"pageview", "tool":"townheritage", "nav":"navigate", "via":"unknown", "ai":"none"}
            landed = dict(initial, journey="start") if first == "pointerdown" else initial
            assert events == [landed], events
            tool.evaluate("""() => {
                document.dispatchEvent(new KeyboardEvent("keydown", {key:"z"}));
                document.dispatchEvent(new PointerEvent("pointerdown"));
            }""")
            assert not tool.evaluate("window.observing.aborted")
            with tool.expect_response("**/event"):
                if first == "pointerdown":
                    tool.locator("input").click()
                else:
                    tool.keyboard.press("q")
            assert tool.evaluate("window.observing.aborted")
            tool.keyboard.press("a")
            tool.locator("input").click()
            assert events == [landed, {"type":"engaged","tool":"townheritage","nav":"navigate"}], events
        events.clear()
        with tool.expect_response("**/event"):
            tool.reload()
        tool.keyboard.press("q")
        assert events == [{"type":"pageview", "tool":"townheritage", "nav":"reload", "via":"reload"}], events
        events.clear()
        with tool.expect_response("**/event"):
            tool.goto(origin + "/about/")
        tool.keyboard.press("q")
        assert len(events) == 1 and events[0]["tool"] == "site"
        events.clear()
        with tool.expect_response("**/event"):
            tool.go_back()
        tool.wait_for_function("!!window.observing")
        assert events == [{"type":"pageview", "tool":"townheritage", "nav":"history", "via":"history"}]
        tool.evaluate("Object.defineProperty(document, 'visibilityState', {value:'hidden', configurable:true})")
        tool.keyboard.press("q")
        assert not tool.evaluate("window.observing.aborted")
        tool.evaluate("delete document.visibilityState; Object.defineProperty(navigator, 'globalPrivacyControl', {value:true})")
        tool.keyboard.press("q")
        assert tool.evaluate("window.observing.aborted")
        assert len(events) == 1
        # A quick input waits for acceptance of the pageview. Failure discards it.
        for status in (204, 429):
            response_status = None
            events.clear()
            with tool.expect_request("**/event"):
                tool.goto(url)
            tool.wait_for_function("!!window.observing")
            tool.keyboard.press("q")
            assert tool.evaluate("window.observing.aborted")
            assert events == [initial] and len(waiting) == 1
            response_status = 204
            expected = "engaged" if status == 204 else "pageview"
            with tool.expect_response(lambda r: r.request.method == "POST" and r.request.post_data_json["type"] == expected):
                waiting.pop().fulfill(status=status, headers={"Access-Control-Allow-Origin": origin})
            tool.keyboard.press("q")
            assert len(events) == (2 if status == 204 else 1)
        response_status = 204
        # The shared page furniture and incidental input must never move a
        # tool up the action ranking. Exercise the same counter as above.
        actions = origin + "/namewaves/"
        tool.route(actions, lambda r: r.fulfill(content_type="text/html", body="""
            <script defer src="/assets/page-views.js"></script>
            <main>
              <cc-finder><input type="search" id="finder"></cc-finder>
              <nav><button data-example>Navigation</button></nav>
              <button id="dismiss">Close</button><a href="#more">More</a>
              <form onsubmit="return false"><input type="search" id="name"><button>Submit</button></form>
              <select id="area"><option>First</option><option>Second</option></select>
              <input type="checkbox" id="pair">
              <button id="random-name"><span>Random name</span></button>
              <a id="csv" download="private.csv" href="#file" onclick="return false">Download</a>
            </main>"""))
        view = dict(initial, tool="namewaves", actions=True)
        signal = dict(type="tool-action", tool="namewaves", nav="navigate")
        is_action = lambda r: r.request.method == "POST" and r.request.post_data_json == signal
        events.clear()
        with tool.expect_response("**/event"):
            tool.goto(actions)
        second = dict(view, journey="second", journeySource="other")
        assert events == [second], events
        with tool.expect_response("**/event"):
            tool.keyboard.press("Tab")
        tool.fill("#finder", "not-a-tool-search")
        tool.click("nav button")
        tool.click("#dismiss")
        tool.click('main > a[href="#more"]')
        tool.evaluate("""() => {
          document.querySelector('#area').dispatchEvent(new Event('change', {bubbles:true}));
          document.querySelector('#pair').click();
          document.querySelector('#random-name').click();
        }""")
        tool.fill("#name", "private search")
        assert events == [second, dict(signal, type="engaged")], events
        with tool.expect_response(is_action):
            tool.locator("#name").blur()
        tool.click("#random-name")
        tool.locator("#area").press("ArrowDown")
        assert events == [second, dict(signal, type="engaged"), signal], events
        for control in ("#area", "form button", "#random-name span", "#csv", "#pair"):
            events.clear()
            with tool.expect_response("**/event"):
                tool.goto(actions)
            with tool.expect_response(is_action):
                if control == "#area":
                    tool.locator(control).press("ArrowDown")
                else:
                    tool.click(control)
            assert [e for e in events if e["type"] != "engaged"] == [view, signal], events
        # Send only the coarse source group. Return the group receipt once,
        # on a committed tool action, never on an incidental key press.
        for host, domain, source in [
            ("www.google.ca", "google.ca", "google"),
            ("mail.google.com", "google.com", "googleOther"),
            ("lite.duckduckgo.com", "duckduckgo.com", "duckduckgo"),
            ("www.bing.com", "bing.com", "bing"),
            ("google.com.example.org", "example.org", None),
        ]:
            events.clear()
            with tool.expect_response("**/event"):
                tool.goto(actions, referer="https://" + host + "/private?q=hidden")
            first = dict(view, via=domain)
            committed = dict(signal)
            if source:
                first["searchSource"] = source
                first["journey"] = "start"
                committed["referral"] = "2026-12-29|" + source + "|" + "a" * 24
            with tool.expect_response("**/event"):
                tool.keyboard.press("Tab")
            with tool.expect_response("**/event"):
                tool.click("#random-name")
            tool.click("#random-name")
            assert events == [first, dict(signal, type="engaged"), committed], events
        # Compare only within the relevant tool. Reselecting a tab and
        # interacting with a toolbar lookalike should never credit an action.
        for key, group, attrs in [
            ("terminalpulse", 'id="pace"', 'id="pace-total"'),
            ("carecompass", '', 'data-shift="overnight" aria-controls="shift-bars"'),
            ("respiratoryseasons", 'id="peak-calendar"', 'data-season-choice="2024-25"'),
            ("postmarkplaces", 'class="counter"', 'data-send="20.01"'),
            ("postmarkplaces", 'class="counter"', 'data-step="1"'),
            ("mainstreetcensus", '', 'id="try-band"'),
        ]:
            landing = origin + "/" + key + "/"
            fixture = f"""<script defer src="/assets/page-views.js"></script>
                <main {group}><cc-discovery><button {attrs} aria-pressed="false">Suggestion</button></cc-discovery>
                <button class="selected" {attrs} aria-pressed="true">Current</button>
                <button class="compare" {attrs} aria-pressed="false">Change</button></main>"""
            tool.route(landing, lambda route: route.fulfill(content_type="text/html", body=fixture))
            events.clear()
            with tool.expect_response("**/event"):
                tool.goto(landing)
            landed = dict(view, tool=key)
            if key == "terminalpulse":
                landed.update(journey="second", journeySource="bing")
            assert events == [landed], events
            with tool.expect_response("**/event"):
                tool.click("cc-discovery button")
            if "step" not in attrs and key != "mainstreetcensus":
                tool.click(".selected")
            assert not any(e["type"] == "tool-action" for e in events)
            expected = dict(signal, tool=key)
            with tool.expect_response(lambda r: r.request.method == "POST" and r.request.post_data_json == expected):
                tool.click(".compare")
            tool.click(".compare")
            assert [e for e in events if e["type"] != "engaged"] == [landed, expected], events
            tool.unroute(landing)
        # An early action waits for the open. Recheck visibility, privacy
        # and the deadline when the server eventually responds.
        for status, change in [(204, ""), (429, ""),
                               (204, "Object.defineProperty(navigator,'doNotTrack',{value:'1'})"),
                               (204, "Object.defineProperty(document,'visibilityState',{value:'hidden'})"),
                               (204, "frames[0].Date.now = () => Date.now() + 1800001")]:
            response_status = None
            events.clear()
            with tool.expect_request("**/event"):
                tool.goto(actions)
            tool.click("#random-name")
            if change:
                tool.evaluate(change)
            assert events == [view] and len(waiting) == 1
            response_status = 204
            accepted = status == 204 and not change
            with tool.expect_response(is_action if accepted else "**/event"):
                waiting.pop().fulfill(status=status, headers={"Access-Control-Allow-Origin": origin})
            if not accepted:
                tool.wait_for_timeout(80)
            assert [e for e in events if e["type"] != "engaged"] == (
                [view, signal] if accepted else [view]), events
        # Marking a browser keeps every event. Only the boolean marker is
        # added, including when another tab marks the profile mid-request.
        events.clear()
        response_status = None
        with tool.expect_request("**/event"):
            tool.goto(actions)
        tool.click("#random-name")
        page.evaluate("localStorage.setItem('coolcode:exclude-browser', '1')")
        response_status = 204
        marked_action = dict(signal, ownerTraffic=True)
        is_marked_action = lambda r: r.request.method == "POST" and r.request.post_data_json == marked_action
        with tool.expect_response(is_marked_action):
            waiting.pop().fulfill(status=204, headers={"Access-Control-Allow-Origin": origin})
        assert events == [view, dict(marked_action, type="engaged"), marked_action], events
        # Both public loaders count marked loads and the toolbar still runs.
        events.clear()
        with tool.expect_response("**/event"):
            tool.goto(actions)
        with tool.expect_response(is_marked_action):
            tool.click("#random-name")
        assert events == [dict(view, ownerTraffic=True), dict(marked_action, type="engaged"), marked_action], events
        events.clear()
        with page.expect_response("**/event"):
            page.goto(start)
        assert page.locator("cc-finder").count() == 1
        assert events == [dict(automated_view("ix-ledger"), ownerTraffic=True)], events
        click = dict(type="click", tool="namewaves", variant="a", experiment="featured")
        with tool.expect_response("**/event"):
            tool.evaluate("data => frames[0].countToolEvent(data)", click)
        assert events[-1] == dict(click, ownerTraffic=True)
        page.evaluate("localStorage.removeItem('coolcode:exclude-browser')")
        with tool.expect_response("**/event"):
            tool.evaluate("data => frames[0].countToolEvent(data)", click)
        assert events[-1] == click
        # A storage restriction alone must not invent a preference.
        events.clear()
        restricted = context.new_page()
        restricted.add_init_script("""Object.defineProperty(window, 'localStorage', {
          get() { throw new DOMException('blocked', 'SecurityError') }
        })""")
        with restricted.expect_response("**/event"):
            restricted.goto(origin + "/about/")
        assert len(events) == 1 and events[0]["tool"] == "site" and "ownerTraffic" not in events[0], events
        restricted.close()
        # A static article, toolbar, or close-only dialog has no eligible task.
        # A matching tool name alone is insufficient for the six custom pages too.
        for slug in ("namewaves", "robotwatch"):
            article = origin + "/" + slug + "/article/"
            tool.route(article, lambda r: r.fulfill(content_type="text/html", body="""
                <script defer src="/assets/page-views.js"></script>
                <main><h1>Record</h1><button>Dismiss</button>
                  <nav><input type="search"></nav><cc-finder><button data-example>Example</button></cc-finder>
                  <input readonly><input type="hidden"><button id="shuffle">Unrelated shuffle</button>
                  <form method="dialog"><button>Close</button></form>
                </main>"""))
            events.clear()
            with tool.expect_response("**/event"):
                tool.goto(article)
            assert events == [dict(initial, tool=slug)], events
        # Starting up with a disabled field is common. Count only its later,
        # trusted use. A dialog submit or toolbar click still cannot count.
        for slug, button in [("datadrawer", "remix"), ("namewaves", "to-peak"), ("statusledger", "export-csv")]:
            sample = origin + "/" + slug + "/activity/"
            tool.route(sample, lambda r: r.fulfill(content_type="text/html", body=f"""
                <script defer src="/assets/page-views.js"></script>
                <main><dialog open><form method="dialog"><button>Close</button></form></dialog>
                  <button id="{button}" disabled hidden><span>Task</span></button>
                </main>"""))
            events.clear()
            with tool.expect_response("**/event"):
                tool.goto(sample)
            expected_view = dict(view, tool=slug)
            assert events == [expected_view], events
            with tool.expect_response("**/event"):
                tool.click("dialog button")
            task = tool.locator("#" + button)
            task.evaluate("b => { b.disabled=false; b.hidden=false }")
            expected_signal = dict(signal, tool=slug)
            with tool.expect_response(lambda r: r.request.method == "POST" and r.request.post_data_json == expected_signal):
                task.click()
            assert events == [expected_view, dict(expected_signal, type="engaged"), expected_signal], events
        # Verify all six feature adapters through the real bridge and registry.
        # An accepted feature marks a page once, with no second generic action.
        tool.add_init_script("""
            const register = document.addEventListener;
            document.addEventListener = function(type, fn, options) {
                if (type === 'input' && options?.signal) window.activityReady = true;
                return register.call(this, type, fn, options);
            };
        """)
        for slug, markup, feature in [
            ("businessbench", '<button id="try-example">Example</button>', "margin-demo"),
            ("importtrail", '<button data-aisle="apples">Apples</button>', "aisle"),
            ("gamblingregulatorwatch", '<button id="fold-groups">Group sites</button>', "grouping"),
            ("robotwatch", '<div id="archive-ready"><button id="request-csv">CSV</button></div>', "export"),
            ("domainalmanac", '<div id="controls"><button id="export">CSV</button></div>', "export"),
            ("sharewareshelf", '<div id="shelf"></div><button id="random">Random item</button>', "item")
        ]:
            sample = origin + "/" + slug + "/"
            tool.route(sample, lambda r: r.fulfill(content_type="text/html", body=
                       '<script defer src="/assets/page-views.js"></script><main>' + markup + '</main>'))
            events.clear()
            with tool.expect_response("**/event"):
                tool.goto(sample)
            assert events == [dict(view, tool=slug, activity=True)], events
            tool.wait_for_function("window.activityReady")
            with tool.expect_response(lambda r: r.request.method == "POST" and r.request.post_data_json.get("used")):
                tool.click("main button")
            tool.click("main button")
            marks = [e for e in events if e["type"] == "tool-activity"]
            assert len(marks) == 1 and marks[0]["marks"][0]["id"] == feature, events
            assert not any(e["type"] == "tool-action" for e in events), events
        # Without navigation timing even a load with no referrer stays unknown.
        tool.add_init_script("performance.getEntriesByType = () => []")
        events.clear()
        with tool.expect_response("**/event"):
            tool.goto(url)
        tool.keyboard.press("q")
        assert events == [{"type":"pageview", "tool":"townheritage", "nav":"unknown", "via":"unknown"}], events
        tool.close()
        # Supply synthetic cross-origin links offline. Never make a production request.
        from playwright.sync_api import expect
        for host, rel, expected in [("github.com", "", "github.com"),
                                    ("branch.example.co.uk", "", "example.co.uk"),
                                    ("github.com", "noreferrer", "unknown")]:
            events.clear()
            entry = "https://" + host + "/private?test=hidden"
            link = f'<a href="{origin}/about/#referrer-test" rel="{rel}">Visit</a>'
            page.route(entry, lambda r: r.fulfill(content_type="text/html", body=link))
            page.goto(entry)
            with page.expect_response("**/event"):
                page.locator("a").click()
            expect(page.locator("#referrer-test output")).to_have_text(
                "No usable referrer" if expected == "unknown" else expected)
            expect(page.locator("#referrer-test [role=status]")).to_contain_text("HTTP 204")
            assert len(events) == 1 and events[0]["via"] == expected and events[0]["nav"] == "navigate"
            assert "hidden" not in json.dumps(events) and "branch" not in json.dumps(events)
        # Only a fixed category may leave the page, even after an app cleans its URL.
        ai_page = context.new_page()
        ai_page.route(origin + "/namewaves/**", lambda r: r.fulfill(content_type="text/html",
            body="""<script>history.replaceState(null,'','/namewaves/')</script>
            <script defer src="/assets/page-views.js"></script>"""))
        for ref, query, expected in [
            ("", "utm_source=chatgpt.com", "chatgpt:tag"),
            ("chatgpt.com", "utm_source=ChatGPT.COM", "chatgpt:both"),
            ("chatgpt.com", "q=chatgpt.com", "chatgpt:ref"),
            ("", "utm_source=chatgpt.com.example", "none"),
            ("", "utm_source=chatgpt%2Ecom&utm_source=claude", "conflict"),
            ("", "utm_source=claude.ai", "claude:tag"),
            ("gemini.google.com", "utm_source=gemini", "gemini:both"),
            ("copilot.microsoft.com", "q=hello", "copilot:ref"),
            ("www.perplexity.ai", "utm_source=chatgpt.com", "conflict"),
            ("google.com", "utm_source=chatgpt.com", "conflict"),
            ("coolcode.ca", "utm_source=chatgpt.com", None),
        ]:
            events.clear()
            with ai_page.expect_response("**/event"):
                ai_page.goto(origin+"/namewaves/?private=hidden&"+query,
                             referer=("https://"+ref+"/hidden?test=hidden") if ref else None)
            assert len(events)==1 and events[0].get("ai")==expected, events
            assert "hidden" not in json.dumps(events) and "utm_source" not in json.dumps(events)
        ai_page.close()
        for path in ("admin", "metrics", "report", "v2", "noticeguide", "pwncheck-kanon", "unknown"):
            requested.clear()
            # Even if a template accidentally includes the counter, fail closed.
            url = origin + "/" + path + "/"
            page.route(url, lambda route: route.fulfill(content_type="text/html", body='<script defer src="/assets/page-views.js"></script>'))
            page.goto(url)
            assert "/metrics/bridge.html" not in requested, path
        # Marking traffic never overrides privacy signals.
        page.evaluate("localStorage.setItem('coolcode:exclude-browser', '1')")
        page.add_init_script("Object.defineProperty(navigator, 'doNotTrack', {get: () => '1'})")
        requested.clear()
        page.goto(origin + "/facts/")
        assert "/metrics/bridge.html" not in requested
    finally:
        context.close()


def check_missing_pages(browser, built):
    """The 404 page keeps its finder without starting another request counter."""
    from urllib.parse import urlsplit
    context = browser.new_context(viewport={"width": 320, "height": 790})
    unexpected = []

    def serve(route):
        r = route.request
        path = urlsplit(r.url).path
        if r.method != "GET" or path in ("/event", "/assets/missing-page.mjs", "/metrics/bridge.html"):
            unexpected.append((r.method, path))
            return route.abort()
        if path == "/assets/tool-finder.js":
            return route.fulfill(path=built / path[1:], content_type="text/javascript")
        if path == "/assets/tool-finder.css":
            return route.fulfill(path=built / path[1:], content_type="text/css")
        if r.resource_type == "document":
            return route.fulfill(status=404, path=built / "404.html", content_type="text/html")
        return route.abort()

    try:
        context.route("**/*", serve)
        page = context.new_page()
        for path in ("/old?private=secret#fragment", "/wp-login.php", "/.env", "/noticeguide/missing",
                     "/404.html", "/admin/secret", "/facts/missing", "/opted-out"):
            if path == "/opted-out":
                page.add_init_script("Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})")
            page.goto("https://coolcode.ca" + path, wait_until="networkidle")
            assert page.locator("h1").is_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if path == "/facts/missing":
                assert page.locator("cc-finder input").is_visible()
                toggle = page.locator('cc-finder button[aria-controls="catalogue"]')
                assert toggle.get_attribute("aria-expanded") == "true"
                assert not page.locator("cc-finder input").evaluate("e => e.matches(':focus')")
                toggle.click()
                assert not page.locator("cc-finder input").is_visible()
                toggle.click()
                assert page.locator("cc-finder input").is_visible()
            assert not unexpected, unexpected
    finally:
        context.close()
