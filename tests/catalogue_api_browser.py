"""Exercise the API explorer without fetching external pages or analytics."""
import json
from playwright.sync_api import expect


def check_catalogue_api(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    try:
        page.goto(base + "/api/")
        search = page.locator("#query")
        expect(search).to_be_enabled()
        expect(page.locator("#record-url")).to_have_text("/api/v1/tools/atip.json")
        assert json.loads(page.locator("#json").inner_text())["id"] == "atip"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        search.fill("zzyyxx-no-such-tool")
        expect(page.locator("#copy")).to_be_disabled()
        expect(page.locator("#destination")).not_to_be_visible()
        search.fill("CanCon Atlas")
        expect(page.locator("#record-url")).to_have_text("/api/v1/tools/cancon-atlas.json")
        expect(page.locator("#destination")).to_have_attribute("href", "https://coolcode.ca/cancon-atlas/")
        page.set_viewport_size({"width": 1250, "height": 840})
        page.locator(".samples").get_by_text("ATIP", exact=True).click()
        page.locator("#records button").nth(1).click()
        assert json.loads(page.locator("#json").inner_text())["id"] != "atip"
        index_requests = [r for r in requests if "/api/v1/" in r]
        assert index_requests == [base + "/api/v1/tools.json"], index_requests
        assert not any("/metrics/" in r or "zzyyxx" in r or "page-views.js" in r for r in requests)
    finally:
        page.close()
