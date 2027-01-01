"""Check the weekly rollover, preview map and the explicit Classic entry link."""
from pathlib import Path
from playwright.sync_api import expect


def check_counter(browser):
    # Exercise the production origin guard without reporting a visit or going online.
    root = Path(__file__).resolve().parents[1] / "dist"
    page = browser.new_page()
    reads = []
    def serve(route):
        url = route.request.url
        if url == "https://intake.coolcode.ca/total":
            reads.append(url)
            assert route.request.method == "GET" and "referer" not in route.request.headers
            payload = {"first":"2026-11-19","last":"2026-12-24","views":8123}
            payload["filtered"] = {"first":"2026-12-24","last":"2026-12-24","views":796}
            if len(reads) <= 2:
                payload["opens"] = {"first":"2026-12-24","last":"2026-12-24",
                                    "views":32 if len(reads) == 1 else 0,
                                    "checked":"2026-12-24T18:15:00.000Z"}
            elif len(reads) == 3:
                # A pre-upgrade response has an eligible count but no review.
                payload["opens"] = {"first":"2026-12-24","last":"2026-12-24","views":400}
            route.fulfill(status=200 if len(reads) <= 3 else 503,
                          headers={"Access-Control-Allow-Origin":"https://coolcode.ca"}, json=payload)
        elif url == "https://coolcode-preview-counter.jeffdyer.workers.dev/total":
            assert len(reads) == 4
            route.fulfill(status=200, headers={"Access-Control-Allow-Origin":"https://coolcode.ca"},
                          json={"first":"2026-11-19","last":"2026-12-24","views":8123,
                                "opens":{"first":"2026-12-24","last":"2026-12-24","views":27,
                                         "checked":"2026-12-24T18:15:00.000Z"}})
        elif url == "https://coolcode.ca/":
            route.fulfill(path=root / "index.html")
        elif (url.startswith("https://coolcode.ca/assets/retro.") and url.endswith(".js")
              or url == "https://coolcode.ca/assets/page-count.mjs?v=6"):
            route.fulfill(path=root / "assets" / url.split("?")[0].split("/")[-1],
                          content_type="text/javascript")
        else:
            route.fulfill(status=204,body="")
    try:
        page.route("**/*",serve)
        page.goto("https://coolcode.ca/")
        def expect_primary(value):
            expect(page.locator("#counter")).to_have_text(value)
            expect(page.locator("#mini-counter, #count-original, #count-original-date")).to_have_count(0)
            expect(page.locator("#site-stats")).not_to_contain_text("8,123")
            expect(page.locator("#site-stats")).not_to_contain_text("796")
            expect(page.locator("#site-stats")).not_to_contain_text("All recorded views")
        def refresh():
            with page.expect_response("https://intake.coolcode.ca/total"):
                page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect_primary("000032")
        expect(page.locator('.trial-strip a[href="#site-stats"]')).to_have_text("Site stats")
        expect(page.locator("#count-note")).to_contain_text("2026")
        expect(page.locator("#site-stats .count-label")).to_have_text("Filtered opens")
        expect(page.locator("#site-stats")).to_contain_text("Excludes reloads")
        expect(page.locator("#site-stats")).to_contain_text("distributed crawls")
        expect(page.locator("#count-time")).to_have_text("Reviewed 2026-12-24 18:15 UTC")
        expect(page.locator("#counter")).to_have_attribute("aria-label","32 filtered opens since " +
            page.locator("#count-note").inner_text().removeprefix("Since ") + ". How counting works")
        assert len(reads) == 1
        refresh()
        expect_primary("000000")
        refresh()
        expect_primary("—")
        expect(page.locator("#count-note")).to_contain_text("unavailable")
        expect(page.locator("#count-time")).to_be_empty()
        refresh()
        expect_primary("000027")
        expect(page.locator("#count-time")).to_have_text("Saved snapshot · Reviewed 2026-12-24 18:15 UTC")
        assert len(reads) == 4
    finally:
        page.close()


def check_retro(browser, base):
    check_counter(browser)
    page = browser.new_page(viewport={"width": 375, "height": 800})
    try:
        page.add_init_script("Date.now = () => Date.parse('2026-12-06T23:59:59Z')")
        page.goto(base + "/?mode=classic#around")
        assert page.locator("html").get_attribute("data-mode") == "classic"
        assert page.url.endswith("/#around")
        first = page.locator("#week-record").get_attribute("href")
        def move(weeks):
            page.evaluate("""n => {
              Date.now = () => Date.parse('2026-11-30T00:00:00Z') + n * 604800000;
              document.dispatchEvent(new Event('visibilitychange'));
            }""", weeks)
            return page.locator("#week-record").get_attribute("href")
        total = page.locator("#weekly-sites").evaluate("el => JSON.parse(el.textContent).length")
        assert len({move(i) for i in range(total)}) == total
        assert move(total) == first
        assert page.locator("#counter").inner_text() == "—"
        page.goto(base + first)
        assert page.locator('#' + first.split('#')[1]).count() == 1
        page.goto(base + "/site-map/")
        page.locator("#map-query").fill("Planet Papers")
        assert page.locator('.cc-map li:visible a[href$="/planetpapers/"]').count() == 1
        assert page.locator('.cc-map li:visible a[href="/planetpapers/find-transit/"]').count() == 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for term, group, path in [
            ("Old Web Explorer", "activities", "/topics/what-happened-to-old-websites/"),
            ("stamp tray", "activities", "/photolab/stamp-tray/"),
            ("Modem Pool", "activities", "/slowweb/modem-pool/"),
            ("Birthday Radio", "activities", "/skygeometry/starlisten/"),
            ("A shift at the lighthouse", "trails", "/explore/#trail-lights"),
            ("Toronto through time", "trails", "/explore/#trail-toronto"),
            ("One More Minute sign", "install", "https://github.com/jsdyer/halifaxnext/tree/main/sign"),
        ]:
            page.locator("#map-query").fill(term)
            assert page.locator(f'#map-{group} li:visible a[href="{path}"]').count() == 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#map-query").fill("")
        assert page.locator(".cc-map li:visible").count() > 350
        page.goto(base + "/explore/")
        expect(page.locator("#found")).to_contain_text("experiences")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#trails summary").press("Enter")
        route = page.locator('.itineraries h2 a[href="#trail-lights"]')
        route.press("Enter")
        visible = page.locator('#experience-list > li:visible')
        expect(visible).to_have_count(4)
        expect(visible.first).to_have_id('light-shift')
        expect(visible.last).to_have_id('ship-fees')
        page.locator("#all-trails").click()
        expect(route).to_be_visible()
        expect(page.locator("#trails summary")).to_be_focused()
        page.locator("#trails summary").press("Enter")
        page.locator("#another").click()
        expect(page.locator(".pick:visible .launch")).to_have_attribute("href", "/trailglass/route-fold/")
        page.locator('[data-filter="play"]').click()
        page.locator("#filter").fill("1892")
        expect(page.locator('#experience-list > li:visible')).to_have_count(1)
        page.locator("#surprise").click()
        assert page.url.endswith("#stamp-shelf") and '1892' not in page.url
        page.locator("#reset").click()
        page.goto(base + "/explore/#make")
        expect(page.locator('#route-fold')).to_be_visible()
        expect(page.locator('#stamp-shelf')).to_be_hidden()
        page.goto(base + "/explore/#from-weatherarchive")
        visible = page.locator('#experience-list > li:visible')
        expect(page.locator('#groundhog-scorecard')).to_be_visible()
        assert all(owner == 'weatherarchive' for owner in visible.evaluate_all('els=>els.map(e=>e.dataset.owner)'))
        page.select_option('#collection', 'trail-dial-up')
        assert page.url.endswith('#trail-dial-up')
        assert visible.evaluate_all('els => els.map(e=>e.id)') == [
            'old-web-explorer', 'modem-pool', 'pocket-freenet', 'one-more-minute']
        expect(visible.first.locator('.step')).to_have_text('Stop 1 of 4')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator('#filter').fill('Chebucto')
        expect(page.locator('#modem-pool')).to_be_visible()
        assert 'Chebucto' not in page.url
        page.locator('#reset').click()
        expect(page.locator('#collection')).to_have_value('')
        expect(page.locator('.step:visible')).to_have_count(0)
        expect(page.locator('#fridge-duel')).to_be_visible()
        page.goto(base + "/news/")
        assert page.locator('link[rel=canonical]').get_attribute('href') == 'https://coolcode.ca/news/'
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        cards = page.locator("article[data-kind]:visible")
        total = cards.count()
        page.locator("#news-query").fill("8,821.721")
        page.locator('button[data-kind="Field Note"]').click()
        assert cards.locator('a[href="/field-notes/scotian-shelf-survey-catches/"]').count()
        assert cards.first.locator(".dir-mark").is_visible()
        page.locator('button[data-kind="Update"]').click()
        assert not cards.locator('a[href="/field-notes/scotian-shelf-survey-catches/"]').count()
        page.locator("#news-query").fill("unmatchedzzzz")
        assert cards.count() == 0
        page.locator('#news-search button[type=reset]').click()
        assert cards.count() == total
        check_processing_note(page, base)
        page.goto(base + "/field-notes/langley-cell-sites-and-coverage/#one-frequency")
        for angle in ("35", "150", "250"):
            page.locator(f'input[value="{angle}"]').check()
            assert page.locator(f".ray.r{angle}").evaluate("e => getComputedStyle(e).strokeWidth") == "7px"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        page.context.close()


def check_processing_note(page, base):
    page.set_viewport_size({"width": 320, "height": 740})
    page.goto(base + "/field-notes/ircc-processing-times-by-country/")
    page.locator("#picker").wait_for()
    assert page.locator("#place option").count() == 212
    page.locator("#filter").fill("Bangladesh")
    assert "28 weeks shorter" in page.locator("#editions").text_content()
    assert "country=BD" in page.locator("#editions a").last.get_attribute("href")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#filter").fill("zzz-no-place")
    assert page.locator("#comparison").is_hidden()
    page.locator('button[data-code="PH"]').click()
    assert "45 days shorter" in page.locator("#editions").text_content()
