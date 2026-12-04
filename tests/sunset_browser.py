"""Exercise Sunset race on the homepage and its standalone page."""


def check_sunset(browser, base):
    page = browser.new_page(timezone_id="Asia/Tokyo")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + "/v2/")
        page.select_option("#visual-choice", "sunset")
        page.locator("#sr-play").wait_for()
        assert "37 min" in page.inner_text("#sr-verdict")
        page.click("#sr-start")
        assert "4 h 19 min" in page.inner_text("#sr-sky-label")
        page.click("#sr-set")
        assert "Vancouver · Sunset" in page.inner_text("#sr-sky-label")
        page.click("#sr-tie")
        assert page.input_value("#sr-speed") == "1028"
        assert "photo finish" in page.inner_text("#sr-verdict")
        page.click("#sr-dec")
        assert "1,211" in page.inner_text("#sr-tie")
        assert "GMT-7" in page.inner_text("#sr-times")
        page.fill("#sr-date", "")
        assert page.is_visible("#sr-error") and not page.is_visible("#sr-results")
        page.click("#sr-june")
        page.select_option("#sr-route", "4")
        page.fill("#sr-speed", "900")
        assert "beat sunset" in page.inner_text("#sr-verdict")
        assert page.is_disabled("#sr-set")
        page.select_option("#sr-route", "3")
        page.fill("#sr-speed", "400")
        assert "GMT-2:30" in page.inner_text("#sr-times")
        assert "22" in page.inner_text("#sr-clock")
        page.goto(base + "/v2/sunset/")
        page.locator("#sr-play").wait_for()
        for width in (320, 720, 1150):
            page.set_viewport_size({"width": width, "height": 800})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator("#dd-sunset").evaluate("e => e.scrollWidth <= e.clientWidth")
        assert not errors, errors
    finally:
        page.close()
    page = browser.new_page(java_script_enabled=False)
    try:
        page.goto(base + "/v2/sunset/")
        assert page.is_visible("#sr-static")
    finally:
        page.close()
