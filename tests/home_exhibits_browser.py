"""Exercise the homepage radio, winter road and salmon exhibits using saved source examples."""
from urllib.parse import parse_qs, urlsplit


def check_spectrum(page):
    panel = page.locator("#dd-spectrum")
    frequency = panel.locator("#sp-frequency")
    wave = panel.locator("#sp-wave")
    panel.locator('[data-sp-mhz="100"]').click()
    assert "3.00" in panel.locator("#sp-wavelength").inner_text()
    original_wave = wave.get_attribute("d")
    panel.locator('[data-sp-mhz="52"]').click()
    assert panel.locator("#sp-exact").input_value() == "52"
    assert panel.locator("#sp-band").inner_text() == "50–54 MHz"
    assert "5.77" in panel.locator("#sp-wavelength").inner_text()
    assert "amateur" in panel.locator("#sp-services").inner_text().lower()
    assert wave.get_attribute("d") != original_wave
    panel.locator('[data-sp-mhz="2412"]').click()
    assert panel.locator("#sp-wavelength").inner_text() == "12.43 cm"
    assert panel.locator("#sp-ruler text").last.text_content() == "30 cm"
    frequency.press("End")
    assert panel.locator("#sp-wavelength").inner_text() == "1.00 mm"
    assert panel.locator("#sp-band").inner_text() == "Table boundary"
    assert panel.locator("#sp-record").is_hidden()
    panel.locator("#sp-exact").fill("60000")
    assert panel.locator("#sp-wavelength").inner_text() == "5.00 mm"
    assert panel.locator("#sp-band").inner_text() != "Table boundary"
    panel.locator("#sp-exact").fill("500")
    assert "59.96 cm" in panel.locator("#sp-wavelength").inner_text()
    assert "broadcasting" in panel.locator("#sp-services").inner_text().lower()
    assert panel.locator('a[href*="ised-isde.canada.ca"]').is_visible()
    destination = urlsplit(panel.locator('a[href*="/spectrum-explorer/"]').get_attribute("href"))
    assert destination.path == "/spectrum-explorer/" and destination.fragment == "freq"
    assert parse_qs(destination.query)["mhz"] == ["500"]


def check_winter_roads(page):
    panel = page.locator("#dd-winterroads")
    day = panel.locator("#wr-day")
    assert "2 of 3" in panel.locator("#wr-count").inner_text()
    assert panel.locator("#wr-section-1").get_attribute("data-state") == "before"
    for _ in range(3):
        day.press("ArrowRight")
    assert "3 of 3" in panel.locator("#wr-count").inner_text()
    assert panel.locator("#wr-path-1").get_attribute("data-state") == "within"
    assert panel.locator("#wr-section-1").get_attribute("data-state") == "within"
    panel.locator("#wr-season").select_option("1994")
    assert panel.locator("#wr-section-2").get_attribute("data-state") == "unknown"
    assert "conflict" in panel.locator("#wr-overlap").inner_text().lower()
    assert panel.locator('a[href="https://www.statsnwt.ca/en/node/1073"]').is_visible()


def check_salmon(page):
    panel = page.locator("#dd-salmon")
    river = panel.locator("#sl-river")
    year = panel.locator("#sl-year")
    count = panel.locator("#sl-count")
    assert river.input_value() == "46239-220"
    assert "3,859,976" in count.inner_text()
    year.press("End")
    assert "354" in count.inner_text()
    panel.locator('[data-sl-year="2012"]').click()
    assert count.inner_text().strip() == "0"
    river.select_option("46098-198")
    panel.locator('[data-sl-year="2002"]').click()
    assert "estimate blank" in count.inner_text().lower()
    river.select_option("46893-291")
    panel.locator('[data-sl-year="2002"]').click()
    assert "no survey row" in count.inner_text().lower()
    assert urlsplit(panel.locator("#sl-record").get_attribute("href")).path == "/salmonlines/series/46893-291/"


def check_new_home_exhibits(browser, base):
    exhibits = (("spectrum", check_spectrum), ("winterroads", check_winter_roads), ("salmon", check_salmon))
    for width in (1440, 320):
        page = browser.new_page(viewport={"width": width, "height": 800})
        try:
            page.goto(base + "/v2/")
            for slug, check in exhibits:
                if width == 320:
                    page.locator("#visual-choice").select_option(slug)
                else:
                    page.locator("#dd-tab-" + slug).click()
                assert page.locator('[role="tabpanel"]:visible').get_attribute("id") == "dd-" + slug
                check(page)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), slug
        finally:
            page.close()

    # The default reading, illustration and record link travel with the static page.
    context = browser.new_context(java_script_enabled=False)
    try:
        static = context.new_page()
        for slug, reading, value, record in (
            ("spectrum", "#sp-wavelength", "3.00 m", 'a[href*="/spectrum-explorer/"]'),
            ("winterroads", "#wr-count", "2 of 3", "#wr-calendar"),
            ("salmon", "#sl-count", "3,859,976", "#sl-record"),
        ):
            static.goto(base + "/v2/" + slug + "/")
            panel = static.locator('[role="tabpanel"]:visible')
            assert panel.get_attribute("id") == "dd-" + slug
            assert value in panel.locator(reading).inner_text()
            assert panel.get_by_role("img").first.is_visible()
            assert panel.locator(record).is_visible()
    finally:
        context.close()
