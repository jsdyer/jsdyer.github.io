"""Exercise the unlisted preview and its source-specific comparisons at both layouts."""
import json

from home_orbit_browser import check_home_orbit


def check_orbit_bookmarks(browser, base):
    context = browser.new_context()
    stale_requests = []

    def cached_desk(route):
        stale_requests.append(route.request.url)
        route.abort()

    context.route("**/assets/desk.js", cached_desk)
    page = context.new_page()
    page.goto(base + "/v2/?view=orbit")
    page.wait_for_url("**/v2/orbit/")
    assert page.locator('[role="tabpanel"]:visible').get_attribute("id") == "dd-orbit"
    assert "somewhere else?" in page.locator("h1").inner_text()
    page.get_by_role("tab", name="Lift locks").click()
    assert page.locator("#lk-scene").is_visible()
    page.go_back()
    assert page.locator("#dd-sky").is_visible()
    page.go_forward()
    assert page.locator("#lk-scene").is_visible()
    page.get_by_role("tab", name="Orbit clock").click()
    page.reload()
    assert page.locator("#dd-sky").is_visible()
    assert not stale_requests, stale_requests
    context.close()

def check_home_preview(browser, base):
    check_orbit_bookmarks(browser, base)
    check_home_orbit(browser, base)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/v2/")
    assert page.locator("#dd-shopfronts").is_visible()
    page.get_by_role("tab", name="Lift locks").click()
    assert page.locator("#dd-lock").is_visible()
    assert "a boat climb?" in page.locator("h1").inner_text()
    page.locator("#lk-range").press("End")
    assert page.locator("#lk-peterborough-height").inner_text() == "19.8 m"
    assert page.locator("#lk-kirkfield-height").inner_text() == "14.9 m"
    page.get_by_role("tab", name="Lift locks").press("ArrowRight")
    assert page.locator("#dd-maps").is_visible()
    page.locator("#dd-map-reveal").press("End")
    assert "1884 map only" in page.locator("#dd-map-reveal").get_attribute("aria-valuetext")
    page.locator("#dd-map-place").select_option("king-and-church")
    page.wait_for_function("document.getElementById('dd-map-record').href.includes('king-and-church')")
    page.get_by_role("tab", name="Gambling licences").click()
    page.get_by_label("Gambling regulator", exact=True).select_option("cga")
    assert "403 of 669" in page.locator("#rg-coverage").inner_text()
    assert page.get_by_role("group", name="Curaçao · Published licence expiry dates by year").is_visible()
    assert page.get_by_role("link", name="Curaçao gambling register").is_visible()
    page.locator('#rg-bars [data-year="2025"]').click()
    assert page.locator('#rg-records').get_attribute("href").endswith("#register-year-2025")
    page.reload()
    assert page.locator("#dd-licences").is_visible()
    assert page.locator('[role="tabpanel"]:visible').count() == 1

    page.set_viewport_size({"width": 320, "height": 740})
    page.locator("#visual-choice").select_option("weather")
    assert page.locator("#dd-weather").is_visible()
    page.locator("#wx-day").press("ArrowRight")
    assert 'missing' in page.locator("#wx-chart").get_attribute("aria-label").lower()
    page.locator("#wx-choice").select_option("whitehorse-yellowknife-snow-depth")
    assert not page.locator("#wx-loom").is_visible()
    page.get_by_role("button", name="Next visual").click()
    assert page.locator("#dd-orbit").is_visible()
    page.locator("#dd-planet").select_option("hd-181433-c")
    assert "HD 181433" in page.locator("#dd-sky").get_attribute("aria-label")
    for key in ("prices", "bus", "licences", "maps", "weather", "orbit", "lock"):
        page.locator("#visual-choice").select_option(key)
        assert page.locator("#dd-" + key).is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), key
    page.locator("#tool-search").fill("Halifax")
    page.locator("#home-search").get_by_role("button").click()
    assert "Halifax" in page.locator("#directory-results").inner_text()
    assert not errors, errors
    page.close()
    offline_controls = browser.new_context(java_script_enabled=False)
    static = offline_controls.new_page()
    static.goto(base + "/v2/")
    assert static.locator("#dd-shopfronts").is_visible()
    static.get_by_role("tab", name="Lift locks").click()
    assert static.locator("#lk-scene").is_visible()
    assert static.get_by_role("link", name="Parks Canada lift data").is_visible()
    static.goto(base + "/v2/licences/")
    record = json.loads(static.locator("#v2-register-dates").text_content())["tobique"]
    assert static.locator("#rg-static").is_visible()
    assert static.locator("#rg-static li").count() == len(record["years"])
    assert static.locator("#rg-static meter").evaluate_all(
        "(bars) => bars.map(bar => bar.value)") == list(record["years"].values())
    assert static.get_by_role("link", name="Tobique expiry calendar").get_attribute("href").endswith("#calendar-title")
    static.goto(base + "/v2/orbit/")
    assert static.locator('[role="tabpanel"]:visible').get_attribute("id") == "dd-orbit"
    assert static.locator("#dd-sky").is_visible()
    assert "somewhere else?" in static.locator("h1").inner_text()
    offline_controls.close()
