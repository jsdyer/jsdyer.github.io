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
    page.route("**/eventradar/regions.json", lambda r: r.fulfill(json={
        "Nova Scotia": [["halifax", "Halifax"]], "New province": [["new-city", "New city"]]}))
    page.route("**/priceatlas/quick.json", lambda r: r.fulfill(json={
        "month": "2026-10", "groups": {"CA": "Canada", "BC": "British Columbia", "NS": "Nova Scotia"},
        "products": [{"id": "v1353834290", "name": "Eggs", "prices": {"CA": 4, "BC": 5}},
                     {"id": "extra", "name": "New item", "prices": {"CA": 0, "NS": None}}]}))
    page.route("**/parkvisits/data/nearby.json", lambda r: r.fulfill(json={
        "towns":{"New City, NS":[44,-63]}, "points":{}}))
    page.route("**/parkvisits/data/edition.json", lambda r: r.fulfill(json={
        "end":"2025-26", "sites":{"Example park":{"2025-26":0}}}))
    page.route("**/parkvisits/model.mjs", lambda r: r.fulfill(content_type="text/javascript",
        body="export const nearest=()=>[{name:'Example park'}], display=String;"))
    embeds = []
    def embed(route):
        embeds.append(route.request.url)
        route.fulfill(content_type="text/html", body="""<script>
          parent.postMessage({type:'coolcode-speed-height',height:456},location.origin)
        </script>""")
    page.route("**/lastmilepercentile/embed/", embed)
    try:
        page.goto(base + "/")
        page.get_by_role("link", name="Quick lookups", exact=True).click()
        box = page.locator("#quick-lookups")
        for mode, width in [("classic", 320), ("dark", 900), ("light", 1260)]:
            page.set_viewport_size({"width": width, "height": 780})
            page.locator(f'.mode-picker button[value="{mode}"]').click()
            assert box.evaluate("el => el.scrollWidth <= el.clientWidth")
        assert not embeds
        box.locator("#quick-test").click()
        expect(box.locator("iframe")).to_have_attribute("height", "456")
        page.evaluate("postMessage({type:'coolcode-speed-height',height:999},location.origin)")
        expect(box.locator("iframe")).to_have_attribute("height", "456")
        box.get_by_role("button", name="Close test", exact=True).click()
        assert len(embeds) == 1 and not box.locator("iframe").count()
        expect(box.locator("#quick-test")).to_be_focused()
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
            ("facility", "Pizza", "/inspectiontrail/", "SU"),
            ("facility", "Montréal & café", "/inspectiontrail/", "QC"),
        ]
        for name, value, path, area in cases:
            page.goto(base + "/v2/orbit/#quick-lookups")
            if area:
                box.locator('select[name="jurisdiction"]').select_option(area)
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
        page.goto(base + "/")
        box.locator("#quick-city").select_option("new-city")
        assert not page.evaluate("localStorage.getItem('coolcode.quick.eventCity')")
        box.locator("#quick-remember").check()
        page.reload()
        expect(box.locator("#quick-city")).to_have_value("new-city")
        expect(box.locator("#quick-park")).to_contain_text("Example park · 0 visits")
        assert box.locator("#quick-park a").get_attribute("href").endswith("?town=New+City%2C+NS#nearby")
        box.locator("#quick-remember").uncheck()
        assert not page.evaluate("localStorage.getItem('coolcode.quick.eventCity')")
        with page.expect_navigation():
            box.get_by_role("button", name="Find events →").click()
        assert page.url == "https://coolcode.ca/eventradar/?city=new-city#workbench"
        page.goto(base + "/v2/orbit/")
        expect(box.locator("#quick-price")).to_contain_text("British Columbia $5.00 · Canada $4.00")
        box.locator("#quick-product").select_option("extra")
        box.locator("#quick-area").select_option("CA,NS")
        expect(box.locator("#quick-price")).to_contain_text("Nova Scotia unavailable · Canada $0.00")
        with page.expect_navigation():
            box.locator("#quick-basket button").click()
        assert parse_qs(urlsplit(page.url).query) == {"product":["extra"], "areas":["CA,NS"]}
        page.goto(base + "/")
        box.locator("#quick-mbps").fill("250.5")
        with page.expect_navigation():
            box.locator("#quick-mbps").press("Enter")
        assert page.url == "https://coolcode.ca/lastmilepercentile/#speed=250.5&direction=download"
        assert len(embeds) == 1
        assert len(visits) == len(cases) + 3
    finally:
        page.close()
    static = browser.new_page(java_script_enabled=False)
    try:
        static.goto(base + "/")
        expect(static.locator("#quick-lookups h3 a:visible")).to_have_count(6)
        expect(static.locator("#quick-lookups input:visible")).to_have_count(0)
    finally:
        static.close()
