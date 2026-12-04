"""Check the unlisted reading trails, their source links and their fallbacks."""
from playwright.sync_api import expect


def check_detours(browser, base):
    url = base + "/v2/detours/"
    page = browser.new_page(viewport={"width": 320, "height": 750})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(url)
        assert "noindex" in page.get_attribute('meta[name="robots"]', "content")
        for mode in ("dark", "classic", "light"):
            page.locator(f'.mode-picker button[value="{mode}"]').click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), mode
        for slug in ("halifax", "travel", "day"):
            route = page.locator("#" + slug)
            count = route.locator(".stop").count()
            seen = set()
            for _ in range(count):
                stop = route.locator(".stop:visible")
                seen.add(stop.locator(".record").get_attribute("href"))
                assert stop.locator(".evidence").get_attribute("href").startswith("/facts/")
                route.locator(".next").press("Enter")
            assert len(seen) == count
            expect(route.locator(".back")).to_be_disabled()
        turn = page.locator(".turn").first
        turn.press("Space")
        expect(page.locator(".answer").first).to_be_visible()
        turn.press("Enter")
        expect(page.locator(".answer").first).to_be_hidden()
        page.goto(url + "#surprise")
        expect(page.locator("#shuffle")).to_contain_text("Another surprise")
        current = page.get_attribute("#pick .evidence", "href")
        page.click("#shuffle")
        expect(page.locator("#pick .evidence")).not_to_have_attribute("href", current)
        page.emulate_media(media="print")
        expect(page.locator(".answer").first).to_be_visible()
        expect(page.locator(".stop").last).to_be_visible()
        assert not errors, errors
    finally:
        page.close()
    plain = browser.new_page(java_script_enabled=False)
    try:
        plain.goto(url)
        expect(plain.locator(".answer").first).to_be_visible()
        expect(plain.locator(".stop").last).to_be_visible()
    finally:
        plain.close()
