"""Check the weekly rollover, preview map and the explicit Classic entry link."""
def check_retro(browser, base):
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
        assert page.locator("#counter").inner_text().isdigit()
        page.goto(base + first)
        assert page.locator('#' + first.split('#')[1]).count() == 1
        page.goto(base + "/v2/site-map/")
        page.locator("#map-query").fill("Planet Papers")
        assert page.locator(".cc-map li:visible a").first.get_attribute("href").endswith("/planetpapers/")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#map-query").fill("")
        assert page.locator(".cc-map li:visible").count() > 350
        page.goto(base + "/v2/news/")
        assert page.locator('link[rel=canonical]').get_attribute('href') == 'https://coolcode.ca/v2/news/'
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
