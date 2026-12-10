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
        if url == "https://coolcode-preview-counter.jeffdyer.workers.dev/total":
            reads.append(url)
            assert route.request.method == "GET" and "referer" not in route.request.headers
            route.fulfill(status=200 if len(reads) == 1 else 503,
                          headers={"Access-Control-Allow-Origin":"https://coolcode.ca"},
                          json={"first":"2026-11-19","last":"2026-12-10","views":8123})
        elif url == "https://coolcode.ca/":
            route.fulfill(path=root / "index.html")
        elif (url.startswith("https://coolcode.ca/assets/retro.") and url.endswith(".js")
              or url == "https://coolcode.ca/assets/page-count.mjs"):
            route.fulfill(path=root / "assets" / url.split("?")[0].split("/")[-1],
                          content_type="text/javascript")
        else:
            route.fulfill(status=204,body="")
    try:
        page.route("**/*",serve)
        page.goto("https://coolcode.ca/")
        for selector in ("#counter","#mini-counter"):
            expect(page.locator(selector)).to_have_text("008123")
        assert len(reads) == 1
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(page.locator("#count-note")).to_contain_text("unavailable")
        for selector in ("#counter","#mini-counter"):
            expect(page.locator(selector)).to_have_text("—")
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
        assert page.locator(".cc-map li:visible a").first.get_attribute("href").endswith("/planetpapers/")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#map-query").fill("")
        assert page.locator(".cc-map li:visible").count() > 350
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
