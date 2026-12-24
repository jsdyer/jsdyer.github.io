"""Exercise the twelve source-backed scenes, including deferred loading and history."""
from urllib.parse import parse_qs, urlsplit


def check_selected_exhibits(browser, base):
    static = browser.new_page(java_script_enabled=False)
    try:
        static.goto(base + "/shopfronts/")
        assert static.locator(".sf-number").all_text_contents() == ["70", "72", "80"]
        assert "vacant" not in static.locator("#dd-shopfronts").inner_text().lower()
        static.locator("#sf-story summary").click()
        assert static.locator("#sf-story ol").is_visible()
    finally:
        static.close()

    page = browser.new_page(viewport={"width": 360, "height": 800}, reduced_motion="reduce")
    errors, lake_requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: lake_requests.append(request.url)
            if "/lake-readings." in request.url else None)
    view = page.locator("#visual-choice")

    def open_exhibit(slug):
        previous = page.locator('[role="tabpanel"]:visible').get_attribute("id")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), previous
        view.select_option(slug)
        assert page.locator('[role="tabpanel"]:visible').get_attribute("id") == "dd-" + slug

    def record_query(selector):
        return parse_qs(urlsplit(page.locator(selector).get_attribute("href")).query)

    try:
        page.goto(base + "/shopfronts/")
        page.locator("#data-desk[data-route-ready]").wait_for()
        assert not lake_requests
        open_exhibit("shopfronts")
        doors = page.locator(".sf-number")
        assert doors.all_text_contents() == ["70", "72", "80"]
        assert "Hiseler" in page.locator("#sf-detail-record").inner_text()
        assert "vacant" not in page.locator("#dd-shopfronts").inner_text().lower()
        page.locator(".sf-edition button:enabled").click()
        assert page.locator('.sf-shop[aria-pressed="true"]').get_attribute("data-state") == "vacant"
        assert doors.all_text_contents() == ["70", "72", "80"]
        assert "Heisler" not in page.locator("#dd-shopfronts").inner_text()
        page.locator("#sf-hint summary").click()
        page.locator("#sf-next").press("Enter")
        assert doors.all_text_contents() == ["72", "80", "90"]
        later = page.locator('.sf-shop').filter(has_text='Heisler')
        assert later.get_attribute("data-display") == "hats"
        def swipe(dx, dy):
            page.locator("#sf-shops").evaluate("""(node, [dx, dy]) => {
              const point = (x, y) => new Touch({identifier:1, target:node, clientX:x, clientY:y});
              node.dispatchEvent(new TouchEvent('touchstart', {touches:[point(150,150)]}));
              node.dispatchEvent(new TouchEvent('touchend', {changedTouches:[point(150+dx,150+dy)]}));
            }""", [dx, dy])
        swipe(100, 5)
        assert doors.all_text_contents() == ["70", "72", "80"]
        swipe(-45, 100)
        assert doors.all_text_contents() == ["70", "72", "80"]
        swipe(-100, 5)
        assert doors.all_text_contents() == ["72", "80", "90"]
        later.click()
        assert "90 Upper Water" in page.locator("#sf-detail-address").inner_text()
        assert "Cunningham" in page.locator("#sf-detail-record").inner_text()
        assert page.locator("#sf-official").get_attribute("href").endswith("238.pdf#page=274")
        page.locator("#sf-story summary").click()
        assert page.locator("#sf-story li").count() == 5
        assert "both 80 and 90" in page.locator("#sf-story").inner_text()
        for revealed in (True, False):
            page.evaluate("window.dispatchEvent(new Event('beforeprint'))")
            assert page.locator("#sf-story").evaluate("node=>node.open") == revealed
            page.evaluate("window.dispatchEvent(new Event('afterprint'))")
            if revealed:
                page.locator("#sf-stops button", has_text="Hat shop").click()
        assert not page.locator("#sf-hint").evaluate("node=>node.open")
        assert doors.all_text_contents() == ["70", "72", "80"]
        assert "vacant" not in page.locator("#dd-shopfronts").inner_text().lower()
        page.locator("#sf-year").select_option("1899–1900")
        page.locator("#sf-address").select_option(label="38 Upper Water")
        assert "Occupancy is unknown" in page.locator("#sf-detail-record").inner_text()
        page.locator(".sf-related").click()
        assert "John Coleman" in page.locator("#sf-detail-record").inner_text()
        page.locator("#sf-stops button", has_text="Oyster saloon").click()
        assert "Rialto Restaurant" in page.locator("#sf-detail-record").inner_text()
        page.locator("#sf-address").select_option("0")
        page.locator("#sf-year").select_option("1899–1900")
        assert "26–28 Upper Water · 1899–1900" in page.locator("#sf-detail-address").inner_text()
        page.locator("#sf-next").click()
        assert "32–34 Upper Water" in page.locator("#sf-detail-address").inner_text()

        open_exhibit("lights")
        page.locator("#lh-left").select_option("pac-386")
        page.locator("#lh-time").press("Home")
        assert page.locator("#lh-source-a").get_attribute("href").endswith("/records/pac-386/")
        assert page.locator("#lh-beacon-a").get_attribute("data-on") == "true"

        assert not lake_requests
        open_exhibit("lakes")
        page.locator("#lv-station").select_option("KEA_SD")
        page.locator("#lv-metric").select_option("temperature")
        page.locator("#lv-depth").press("End")
        assert len(lake_requests) == 1
        assert "KEA_SD" in page.locator("#lv-meta").inner_text()
        assert record_query("#lv-record")["metric"] == ["temperature"]
        assert float(record_query("#lv-record")["depth"][0]) > 0
        page.locator("#lv-station").select_option("BAY_SD")
        assert record_query("#lv-record")["station"] == ["BAY_SD"]
        assert parse_qs(urlsplit(page.url).query)["lake"] == ["BAY_SD"]

        open_exhibit("fountains")
        assert "lake" not in parse_qs(urlsplit(page.url).query)
        page.locator("#ft-speed:enabled").wait_for()
        times = page.locator("#ft-times tr")
        assert times.nth(0).locator("td").all_text_contents() == ["13 min", "14 min"]
        assert times.nth(2).locator("td").all_text_contents() == ["4 min", "5 min"]
        page.locator("#ft-speed").press("Home")
        assert times.last.locator("td").all_text_contents() == ["64 min", "72 min"]
        page.select_option("#ft-radius", "50")
        assert times.last.locator("td").all_text_contents() == ["—", "72 min"]
        assert page.locator("#ft-leg").is_hidden()
        page.select_option("#ft-season", "all")
        assert page.locator("#ft-leg").is_visible()
        page.locator("#ft-position:enabled").press("End")
        assert times.last.locator("td").all_text_contents() == ["Here", "Here"]
        page.select_option("#ft-season", "year")
        assert times.last.locator("td").all_text_contents() == ["—", "Here"]
        assert "No further matching fountain" in page.locator("#ft-next").inner_text()

        open_exhibit("moonshadow")
        page.locator("#ms-day:enabled").press("Home")
        assert page.locator("#ms-length").inner_text() == "Lunar night"
        page.locator("#ms-day").press("ArrowRight")
        assert page.locator("#ms-length").inner_text() == "6.33 m"
        assert record_query("#ms-record")["date"] == ["2024-03-19"]

        open_exhibit("labels")
        page.locator('#ml-grid button[data-id="balanced-espresso"][data-key="processing"]').click()
        assert "Laval" in page.locator("#ml-evidence").inner_text()
        assert page.locator("#ml-art-balanced-espresso").is_visible()
        page.locator("#ml-side-title").click()
        assert "Laval" in page.locator("#ml-side-rows").inner_text()
        page.locator("#ml-tag").click()
        assert "undocumented" in page.locator("#ml-evidence").inner_text()
        page.locator('[data-ml-layer="ownership"]').click()
        assert page.locator("#ml-heading").inner_text() == "Ownership"
        page.locator("#ml-product").select_option("veritas-block-plane")
        assert page.locator("#ml-evidence").inner_text().strip()
        assert page.locator("#ml-record").get_attribute("href").endswith("/veritas-block-plane/")

        open_exhibit("patchbay")
        page.locator("#pb-network").select_option(index=10)
        chosen = page.locator("#pb-network").input_value()
        assert page.locator('.pb-port[aria-pressed="true"]').get_attribute("data-index") == chosen
        assert page.locator("#pb-history span").count() == 4
        page.locator("#pb-exchange").select_option("703")
        page.locator("#pb-date").press("Home")
        assert page.locator("#pb-join").inner_text() == page.locator("#pb-leave").inner_text() == "0"
        params = record_query("#pb-record")
        assert params["exchange"] == ["703"] and params["from"] == params["to"]

        open_exhibit("desktop")
        page.locator('[data-pc-app="mail"]').click()
        page.locator("#pc-left").select_option("ns")
        assert page.locator("#pc-left-value").inner_text().rstrip("*").endswith("%")
        assert page.locator('[data-pc-app="mail"]').get_attribute("aria-pressed") == "true"
        assert record_query("#pc-record")["area"] == ["ns"]

        # Switch away before the grain panel arrives, then revisit it using Back.
        # Installing an inactive panel must preserve the visible scene.
        waiting = []
        page.route("**/grain.panel.*.json", lambda route: waiting.append(route))
        with page.expect_request(lambda request: "/grain.panel." in request.url):
            open_exhibit("grain")
        open_exhibit("compass")
        page.locator("#co-bearing:enabled").press("Home")
        assert page.locator("#co-halifax").inner_text() == "343.92°"
        page.locator("#co-reset").click()
        assert "2.12 km" in page.locator("#co-summary").inner_text()
        assert "2.24 km" in page.locator("#co-summary").inner_text()
        assert "344.76°" in page.locator("#co-correct").inner_text()
        page.locator("#co-distance").press("Home")
        assert "0.00 km" in page.locator("#co-summary").inner_text()
        assert len(waiting) == 1
        waiting[0].continue_()
        page.locator("#gr-year").wait_for(state="attached")
        assert page.locator('[role="tabpanel"]:visible').get_attribute("id") == "dd-compass"
        page.go_back()
        page.locator("#gr-province").select_option("Manitoba")
        page.locator("#gr-year").press("Home")
        assert record_query("#gr-link")["a"][0].startswith("Manitoba/")
        assert page.locator("#gr-cells rect").count() > 0

        open_exhibit("wikipedia")
        page.locator("#wk-lang").select_option("fr")
        page.locator("#wk-day").press("Home")
        date = page.locator("#wk-date").get_attribute("datetime")
        assert record_query("#wk-link")["date"] == [date]
        assert page.locator("#wk-source").get_attribute("href").endswith(date.replace("-", "/"))

        open_exhibit("gifts")
        page.locator("#gf-recipient").select_option("1")
        selected = page.locator("#gf-recipient option:checked").inner_text()
        assert selected in page.locator("#gf-detail").inner_text()
        assert page.locator('[data-gf-index="1"]').get_attribute("aria-pressed") == "true"

        # Selecting a donor downloads just that history. If the download fails,
        # the existing chart, dropdown and evidence must still agree.
        original = page.input_value("#gf-donor")
        route = "**/records/gifts/896568417RR0001.json*"
        page.route(route, lambda r: r.fulfill(status=503, body="Offline"))
        page.select_option("#gf-donor", "896568417RR0001")
        page.wait_for_function("document.querySelector('#gf-load').textContent.includes('Could not load')")
        assert page.input_value("#gf-donor") == original
        assert original in page.locator("#gf-record").get_attribute("href")
        page.unroute(route)
        page.select_option("#gf-donor", "896568417RR0001")
        page.locator("#gf-period:enabled").press("End")
        assert "896568417RR0001" in page.locator("#gf-record").get_attribute("href")
        assert page.locator("#gf-cra").get_attribute("href").startswith("https://open.canada.ca/")
        assert page.locator("#gf-load").is_hidden()

        open_exhibit("lakes")
        assert page.locator("#lv-station").input_value() == "BAY_SD"
        assert len(lake_requests) == 1
        assert not errors, errors
        # A failed lazy request still offers a working full-page route.
        # Start on a fixed exhibit. The random homepage can load lights
        # before the simulated failure is installed.
        page.route("**/lights.panel.*.json", lambda route: route.abort())
        page.goto(base + "/shopfronts/")
        page.locator("#data-desk[data-route-ready]").wait_for()
        open_exhibit("lights")
        page.get_by_role("link", name="Open Lighthouse signals directly").click()
        page.locator("#lh-time:enabled").press("Home")
        assert page.locator("#lh-beacon-a").get_attribute("data-on") == "true"
    finally:
        page.close()
