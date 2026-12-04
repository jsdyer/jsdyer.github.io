"""Check destination contracts without fetching independent tool data in CI."""
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect


def check_quick_lookups(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 720})
    visits = []

    def destination(route):
        visits.append(route.request.url)
        route.fulfill(content_type="text/html", body="<title>Destination</title>")

    page.route("https://coolcode.ca/**", destination)
    try:
        page.goto(base + "/v2/")
        page.get_by_role("link", name="Quick lookups", exact=True).click()
        box = page.locator("#quick-lookups")
        for mode, width in [("classic", 320), ("dark", 900), ("light", 1260)]:
            page.set_viewport_size({"width": width, "height": 780})
            page.locator(f'.mode-picker button[value="{mode}"]').click()
            assert box.evaluate("el => el.scrollWidth <= el.clientWidth")
        field = box.locator("#quick-request")
        field.fill("  ")
        field.press("Enter")
        assert not field.evaluate("el => el.validity.valid")
        assert not visits
        cases = [
            ("industry", "7225", "/businessbench/records/", None),
            ("request", '  "Québec & rail" + fees  ', "/atip/", None),
            ("facility", "Pizza & pasta", "/inspectiontrail/", "NS"),
            ("facility", "Café", "/inspectiontrail/", "TO"),
        ]
        for name, value, path, area in cases:
            page.goto(base + "/v2/orbit/#quick-lookups")
            if area:
                box.locator("select").select_option(area)
            field = box.locator("#quick-" + name)
            field.fill(value)
            with page.expect_navigation():
                field.press("Enter")
            url = urlsplit(page.url)
            assert (url.scheme, url.netloc, url.path) == ("https", "coolcode.ca", path)
            if area:
                assert parse_qs(url.query) == {"q": [value.strip()], "jurisdiction": [area], "lookup": ["1"]}
            else:
                assert parse_qs(url.fragment) == {"q": [value.strip()]}
                assert url.query == ""
        assert len(visits) == len(cases)
    finally:
        page.close()
    static = browser.new_page(java_script_enabled=False)
    try:
        static.goto(base + "/v2/")
        expect(static.locator("#quick-lookups h3 a:visible")).to_have_count(3)
        expect(static.locator("#quick-lookups input:visible")).to_have_count(0)
    finally:
        static.close()
