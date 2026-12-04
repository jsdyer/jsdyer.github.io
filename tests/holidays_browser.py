"""Exercise shared, single-region and shifted holiday dates in the V2 Explorer."""


def check_holidays(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 850})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + "/v2/")
        page.select_option("#visual-choice", "holidays")
        page.locator("#hy-play").wait_for()
        summary = page.inner_text("#hy-total")
        assert all(s in summary for s in ("BC 11", "NS 6", "6 shared")), summary
        assert page.locator(".hy-page em").all_text_contents() == ["Family Day", "Heritage Day"]
        page.select_option("#hy-filter", "different")
        assert page.locator("#hy-days button").count() == 1
        page.select_option("#hy-filter", "one")
        assert page.locator("#hy-days button").count() == 5
        page.click('#hy-days button[value="2026-11-11"]')
        assert page.locator(".hy-page em").all_text_contents() == ["Remembrance Day", "No holiday listed"]
        page.select_option("#hy-a", "NS")
        assert page.locator("#hy-empty").is_visible()
        page.select_option("#hy-b", "ON")
        page.select_option("#hy-filter", "both")
        page.select_option("#hy-year", "2027")
        assert page.locator("#hy-ns").is_hidden()
        page.select_option("#hy-mode", "observed")
        assert page.locator('#hy-days button[value="2027-12-27"]').count() == 1
        page.goto(base + "/v2/holidays/")
        page.locator("#hy-play").wait_for()
        for width in (320, 720, 1150):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.locator("#dd-holidays").evaluate("e=>e.scrollWidth<=e.clientWidth"), width
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
    finally:
        page.close()
