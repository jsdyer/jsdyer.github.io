"""Check the preview's oil export shares in the lazy view and direct route."""


def check_oil(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 850})
    try:
        page.goto(base + "/v2/")
        page.select_option("#visual-choice", "oil")
        page.wait_for_selector("#oil-stage")
        assert page.locator("#oil-marks use").count() == 100
        assert page.locator("#oil-modes strong").all_text_contents() == ["85", "13", "2"]
        page.click('#oil-modes [data-oil="marine"]')
        assert page.locator("#oil-marks use:not(.oil-muted)").count() == 13
        assert "7% in 2021 to 13% in 2025" in page.inner_text("#oil-reading")
        page.locator("#oil-years button").filter(has_text="2024").click()
        assert page.locator("#oil-marks use:not(.oil-muted)").count() == 9
        assert "2024" in page.inner_text("#oil-report")
        assert "annual-trade-summary" in page.get_attribute("#oil-report", "href")
        page.locator('#oil-modes [data-oil="rail"]').press("Enter")
        assert page.locator("#oil-history b").all_text_contents() == ["4%", "2%", "2%"]
        page.click("#oil-reset")
        assert not page.locator("#oil-marks .oil-muted").count()
        page.goto(base + "/v2/oil/?mode=classic")
        page.wait_for_selector("#oil-stage")
        page.locator('#oil-marks use[data-oil="rail"]').last.click()
        assert page.get_attribute('#oil-modes [data-oil="rail"]', 'aria-pressed') == 'true'
        page.locator("#oil-sources summary").click()
        for width in (320, 720, 1200):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.locator("#dd-oil").evaluate("el => el.scrollWidth <= el.clientWidth"), width
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        page.close()

    static = browser.new_page(java_script_enabled=False)
    try:
        static.goto(base + "/v2/oil/")
        assert static.locator("#oil-sources table").is_visible()
        assert static.locator("#oil-sources tbody a").count() >= 3
        assert "85%" in static.inner_text("#oil-sources")
    finally:
        static.close()
