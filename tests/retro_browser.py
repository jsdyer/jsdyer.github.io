"""Check the weekly rollover, preview map and the explicit Classic entry link."""
def check_retro(browser, base):
    page = browser.new_page(viewport={"width": 375, "height": 800})
    try:
        page.add_init_script("Date.now = () => Date.parse('2026-12-06T23:59:59Z')")
        page.goto(base + "/v2/?mode=classic#around")
        assert page.locator("html").get_attribute("data-mode") == "classic"
        assert page.url.endswith("/v2/#around")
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
    finally:
        page.context.close()
