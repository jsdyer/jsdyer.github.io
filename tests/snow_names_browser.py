"""Exercise the historical exhibits on the homepage and at their direct URLs."""


def check_snow_names(browser, base):
    page = browser.new_page(viewport={"width":320, "height":850})
    errors = []
    page.on("pageerror", lambda exc:errors.append(str(exc)))
    try:
        page.goto(base + "/v2/")
        assert page.locator("#dd-shopfronts").is_visible()
        page.select_option("#visual-choice", "snow")
        page.locator("#sn-interactive").wait_for()
        assert page.inner_text("#sn-value") == "125 cm"
        assert "15 cm above" in page.inner_text("#sn-detail")
        page.click("#sn-start")
        assert page.inner_text("#sn-value") == "36 cm"
        page.fill("#sn-day","18")
        assert "estimated" in page.inner_text("#sn-value")
        page.click("#sn-peak")
        assert page.input_value("#sn-day") == "20"
        page.select_option("#sn-place", label="Halifax · February 2004")
        assert page.get_attribute("#sn-day","max") == "29"
        assert page.inner_text("#sn-value") == "81 cm"
        assert "8202250" in page.get_attribute("#sn-record","href")
        page.select_option("#sn-place",label="Toronto · January 1999")
        page.click("#sn-start")
        assert page.inner_text("#sn-value") == "Trace"
        assert not page.locator("#sn-pointer").is_visible()
        page.select_option("#visual-choice","classroom")
        page.locator("#cr-play").wait_for()
        assert "283 registrations" in page.inner_text("#cr-detail")
        page.locator("#cr-F button").first.click()
        assert "Ashley" in page.get_attribute("#cr-name","href")
        page.click("#cr-last")
        assert "No entry" in page.inner_text("#cr-detail")
        page.click("#cr-prev")
        assert "registrations" in page.inner_text("#cr-detail")
        page.fill("#cr-slider","1971")
        assert page.locator("#cr-F button").count() == 6
        page.fill("#cr-slider","1960")
        assert "Peter" in page.inner_text("#cr-M")
        page.select_option("#cr-area","canada")
        assert int(page.input_value("#cr-slider")) >= 1991
        assert "statcan.gc.ca" in page.get_attribute("#cr-source","href")
        for slug, control in [("snow","#sn-day"),("classroom","#cr-slider")]:
            page.goto(base + "/v2/"+slug+"/")
            page.locator(control).wait_for()
            for width in (320,720,1150):
                page.set_viewport_size({"width":width,"height":850})
                assert page.locator("#dd-"+slug).evaluate("e=>e.scrollWidth<=e.clientWidth"), (slug,width)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors,errors
    finally:
        page.close()
