"""Exercise same-instant city windows, clock changes, lazy and direct views."""


def check_windows(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800}, timezone_id="Asia/Tokyo")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + "/shopfronts/")
        assert page.locator("#dd-shopfronts").is_visible()
        assert "jeffrey@coolcode.ca" in page.locator(".conversation a[href^=mailto]").get_attribute("href")
        page.select_option("#visual-choice", "windows")
        page.locator("#tw-interactive").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("#dd-windows").evaluate("el => el.scrollWidth <= el.clientWidth")
        page.fill("#tw-date", "2026-12-04")
        page.click("#tw-sunset")
        assert page.locator("#dd-windows h2").all_text_contents() == ["4:34 pm", "1:34 pm"]
        assert "3 h 41 min" in page.inner_text("#tw-compare")
        assert "UTC−7" in page.locator(".tw-day").last.inner_text()
        page.locator("#tw-time").press("Home")
        assert "Dec 3, 2026" in page.locator(".tw-day").last.inner_text()
        page.select_option("#tw-right", "St. John’s")
        assert "UTC−3:30" in page.locator(".tw-day").last.inner_text()
        assert page.locator("#dd-windows h2").last.inner_text() == "12:30 am"
        # The slider spans real elapsed minutes, even when the wall hour repeats.
        page.fill("#tw-date", "2026-03-08")
        assert page.get_attribute("#tw-time","max") == "1379"
        page.fill("#tw-date", "2026-11-01")
        assert page.get_attribute("#tw-time","max") == "1499"
        page.select_option("#tw-left","Vancouver")
        assert page.get_attribute("#tw-time","max") == "1439"
        page.select_option("#tw-left","Iqaluit")
        page.fill("#tw-date", "2026-06-21")
        page.locator("#tw-time").press("Home")
        assert "twilight" in page.locator(".tw-state").first.inner_text()
        assert "20 h" in page.locator(".tw-events").first.inner_text()
        page.click("#tw-now")
        assert "Iqaluit" in page.get_attribute("#tw-time","aria-valuetext")
        page.reload()
        page.locator("#tw-interactive").wait_for()
        assert page.locator(".tw-art svg").count() == 2
        assert not errors, errors
    finally:
        page.close()
