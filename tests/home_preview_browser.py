"""Exercise the public homepage and its source-specific comparisons at both layouts."""
import json

from astronomy_browser import check_astronomy
from home_weather_browser import check_weather
from home_orbit_browser import check_home_orbit


def check_orbit_bookmarks(browser, base):
    context = browser.new_context()
    stale_requests = []

    def cached_desk(route):
        stale_requests.append(route.request.url)
        route.abort()

    context.route("**/assets/desk.js", cached_desk)
    page = context.new_page()
    # Follow the actual legacy landing page, preserving both search and fragment.
    bookmark = "?ref=old%20home&tag=one&tag=two#directory"
    page.goto(base + "/v2/" + bookmark)
    page.wait_for_url(base + "/" + bookmark)
    assert page.url == base + "/" + bookmark
    assert page.locator("#directory").is_visible()
    assert page.locator('link[rel="canonical"]').get_attribute("href") == "https://coolcode.ca/"
    # Shared URLs retain query parameters, selection fragments and the old feed bytes.
    for path in ("link/#button-aurora", "news/?ref=old%20home#how-canada-works", "garden/light/#sample"):
        page.goto(base + "/v2/" + path)
        page.wait_for_url(base + "/" + path)
    for path in ("news/feed.xml", "news/releases.xml", "latest/feed.xml", "link/buttons/aurora.gif"):
        old = page.request.get(base + "/v2/" + path)
        new = page.request.get(base + "/" + path)
        assert old.ok and new.ok and old.body() == new.body(), path
    page.goto(base + "/v2/?view=orbit")
    page.wait_for_url("**/orbit/")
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

def check_latest(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 780})
    edition = page.request.get(base + "/latest/items.json").json()
    page.clock.set_fixed_time(edition["checked"])
    page.goto(base + "/#latest")
    page.locator('.ld-controls').wait_for()
    assert page.locator('#field-notes ~ #latest').count() == 1
    assert not page.locator('#latest .ld-card').count()
    lines = page.locator('#latest .ld-line')
    topics = lines.evaluate_all('items => items.map(item => item.dataset.topic)')
    current = page.evaluate('''edition => {
        const end = Date.parse(edition.checked);
        const start = Math.floor(end/86400000)*86400000 - 6*86400000;
        return edition.items.filter(i => start <= Date.parse(i.when) && Date.parse(i.when) <= end)
          .map(i => i.topic);
    }''', edition)
    assert len(topics) == min(3,len(current))
    assert len(set(topics)) == min(3,len(set(current)))
    if topics:
        assert lines.first.locator('a').get_attribute('href').startswith('/latest/#item-')
    assert page.locator('.ld').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    page.locator('.ld [data-days="1"]').click()
    assert page.locator('.ld-all').get_attribute('href').endswith('?days=1')
    page.locator('.ld-all').click()
    page.locator('.ld-full .ld-controls').wait_for()
    assert page.locator('[data-days="1"]').get_attribute('aria-pressed') == 'true'
    assert page.locator('.ld-card:visible time').evaluate_all('els => els.every(e => e.dateTime.length > 10)')
    page.locator('[data-days="30"]').click()
    page.fill('#ld-query', 'unlikely-search-test-0000')
    assert not page.locator('.ld-card:visible').count()
    page.fill('#ld-query', '')
    count = len(edition['items'])
    assert page.locator('.ld-card:visible').count() == min(12, count)
    if count > 12:
        page.locator('.ld-more').click()
        assert page.locator('.ld-card:visible').count() == min(24, count)
        page.goto(base + '/latest/#' + edition['items'][-1]['id'])
        assert page.locator('.ld-card:target').is_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.context.close()


def check_home_preview(browser, base):
    check_astronomy(browser, base)
    check_latest(browser, base)
    check_visual_wheel(browser, base)
    check_tide_link(browser, base)
    check_weather(browser, base)
    check_explorer_window(browser, base)
    check_orbit_bookmarks(browser, base)
    check_home_orbit(browser, base)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/shopfronts/")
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
    snapshot = json.loads(page.locator("#v2-register-dates").text_content())["cga"]
    coverage = f'{sum(snapshot["years"].values())} of {snapshot["total"]}'
    assert coverage in page.locator("#rg-coverage").inner_text()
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
    page.locator("#visual-choice").select_option("bus")
    page.click("#dd-east")
    assert page.is_hidden("#dd-vancouver") and page.is_visible("#dd-east-proof")
    assert page.inner_text("#dd-in") == "157" and page.inner_text("#dd-out") == "246"
    page.locator("#dd-hfx-hour").fill("32")
    assert page.inner_text("#dd-in") == "189" and page.inner_text("#dd-out") == "161"
    page.select_option("#dd-hfx-route", "90")
    assert "Larry Uteck" in page.get_attribute("#dd-hfx-chart", "aria-label")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click("#dd-west")
    assert page.is_visible("#dd-bus-chart") and page.is_hidden("#dd-east-proof")
    page.locator("#visual-choice").select_option("prices")
    assert page.locator("#dd-product option").count() >= 100
    assert "$0.31 less" in page.inner_text("#dd-difference")
    page.select_option("#dd-product", label="Roasted or ground coffee, 340 grams")
    assert "coffee" in page.inner_text("#dd-difference")
    page.locator("#dd-month").press("Home")
    assert "2025-11-01" in page.get_attribute("#dd-price-source", "href")
    page.click("#dd-gap")
    assert "Nov 2025" in page.inner_text("#dd-difference")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#tool-search").fill("Halifax")
    page.locator("#home-search").get_by_role("button").click()
    assert "Halifax" in page.locator("#directory-results").inner_text()
    marks = page.locator("#directory-results h3 a .dir-mark[aria-hidden=true]")
    assert marks.count() == page.locator("#directory-results .dir-card").count() > 0
    assert "catalogue-marks.webp" in marks.first.evaluate("(el) => getComputedStyle(el).backgroundImage")
    page.locator("#directory-reset").click()
    page.locator('#directory [data-mode="install"]').click()
    assert marks.first.get_attribute("data-finder-kind") == "install"
    assert not errors, errors
    page.close()
    offline_controls = browser.new_context(java_script_enabled=False)
    static = offline_controls.new_page()
    static.set_viewport_size({"width": 320, "height": 780})
    static.goto(base + "/")
    assert static.locator("h1").text_content().strip() == "CoolCode.ca Free Canadian data tools"
    static.locator("#tool-subjects > summary").press("Enter")
    static.locator("#tool-subjects details summary").first.press("Enter")
    assert static.locator("#tool-subjects details[open] a").first.is_visible()
    assert static.evaluate("document.documentElement.scrollWidth <= innerWidth")
    static.locator("#experience-index > summary").press("Enter")
    static.locator("#activity-explore").press("Enter")
    assert static.locator('#experience-index a[href="/topics/what-happened-to-old-websites/"]').is_visible()
    static.locator("#example-index > summary").press("Enter")
    static.locator("#example-group-0").press("Enter")
    assert static.locator('#example-index a[href="/priceatlas/nunavut-food-price-survey/"]').is_visible()
    assert static.evaluate("document.documentElement.scrollWidth <= innerWidth")
    static.set_viewport_size({"width": 1280, "height": 720})
    assert static.locator("#dd-shopfronts").is_visible()
    initial_marks = static.locator("#directory-results h3 a .dir-mark[data-tool-id]")
    positions = initial_marks.evaluate_all("els => els.map(el => getComputedStyle(el).backgroundPosition)")
    assert len(set(positions)) == len(positions) == 4
    static.get_by_role("tab", name="Lift locks").click()
    assert static.locator("#lk-scene").is_visible()
    assert static.get_by_role("link", name="Parks Canada lift data").is_visible()
    static.goto(base + "/licences/")
    registers = json.loads(static.locator("#v2-register-dates").text_content())
    assert "tobique" not in registers
    record = registers["cga"]
    assert static.locator("#rg-static").is_visible()
    assert static.locator("#rg-static li").count() == len(record["years"])
    assert static.locator("#rg-static meter").evaluate_all(
        "(bars) => bars.map(bar => bar.value)") == list(record["years"].values())
    assert static.get_by_role("link", name="Curaçao licence entries").get_attribute("href").endswith("/regulators/cga/")
    static.goto(base + "/orbit/")
    assert static.locator('[role="tabpanel"]:visible').get_attribute("id") == "dd-orbit"
    assert static.locator("#dd-sky").is_visible()
    assert "somewhere else?" in static.locator("h1").inner_text()
    offline_controls.close()


def check_explorer_window(browser, base):
    """Hold the lazy request open and check the same frame before, during and after."""
    for mode, width in (("classic", 1440), ("dark", 390), ("light", 320)):
        page = browser.new_page(viewport={"width": width, "height": 800})
        try:
            page.goto(f"{base}/?mode={mode}")
            page.wait_for_selector("#data-desk[data-route-ready]")
            page.evaluate("document.fonts.ready")
            frame = page.locator(".instrument-slot")

            def bounds():
                # Choosing a tab can scroll the document to its control.
                return frame.evaluate("""el => {
                    const r = el.getBoundingClientRect();
                    return [r.top + scrollY, r.left, r.width, r.height].map(Math.round);
                }""")

            opening = page.locator("#dd-shopfronts")
            assert opening.evaluate("el => el.scrollHeight <= el.clientHeight + 1")
            page.get_by_role("button", name="Back to visuals").click()
            assert page.locator('[data-desk-tab="shopfronts"]').evaluate("el => el === document.activeElement")
            # The page stays in place during a slow switch in the default view.
            waiting = []
            page.route("**/*classroom*panel*.json", lambda route: waiting.append(route))
            picker = page.locator("#visual-choice")
            original = bounds()
            with page.expect_request("**/*classroom*panel*.json"):
                picker.select_option("classroom")
            assert bounds() == original, (mode, "full height loading", bounds(), original)
            waiting.pop().continue_()
            page.locator("#cr-play").wait_for()
            assert page.locator("#dd-classroom").evaluate("el => el.scrollHeight <= el.clientHeight + 1")
            picker.select_option("shopfronts")
            page.get_by_role("button", name="Use compact window").click()
            original = bounds()
            held = []
            page.route("**/*compass*panel*.json", lambda route: held.append(route))
            with page.expect_request("**/*compass*panel*.json"):
                picker.select_option("compass")
            page.wait_for_selector("#dd-compass[data-pending-panel]")
            assert bounds() == original, (mode, "loading", bounds(), original)
            picker.select_option("orbit")
            assert bounds() == original, (mode, "second selection")
            held.pop().continue_()
            page.wait_for_selector("#dd-compass .dd-proof", state="attached")
            assert page.locator("#dd-orbit").is_visible()
            page.go_back()
            panel = page.locator("#dd-compass")
            panel.wait_for()
            assert bounds() == original, (mode, "back")
            page.get_by_role("button", name="Jump to sources").click()
            assert panel.evaluate("el => el.scrollTop > 0")
            page.get_by_role("button", name="Show full height").click()
            assert panel.evaluate("el => el.scrollHeight <= el.clientHeight + 1")
            page.get_by_role("button", name="Use compact window").click()
            assert bounds() == original, (mode, "restored")
            page.go_forward()
            assert bounds() == original, (mode, "forward", bounds(), original)
            page.go_back()
            page.emulate_media(media="print")
            assert panel.evaluate("el => getComputedStyle(el).overflow === 'visible'")
            assert not page.locator(".dd-window-controls").is_visible()
        finally:
            page.close()


def check_visual_wheel(browser, base):
    """Use real wheel input, including release to page scrolling at the last tab."""
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    try:
        page.goto(base + "/shopfronts/")
        page.wait_for_selector("#data-desk[data-route-ready]")
        page.evaluate("document.fonts.ready")
        rail = page.locator(".dd-top")
        rail.hover()
        top = page.evaluate("scrollY")
        page.mouse.wheel(0, 100)
        page.wait_for_function("document.querySelector('.dd-top').scrollLeft > 10")
        assert page.evaluate("scrollY") == top
        assert page.locator("#dd-shopfronts").is_visible()
        page.mouse.wheel(0, -100)
        page.wait_for_function("document.querySelector('.dd-top').scrollLeft < 1")
        # Leave zoom and horizontal wheel input to the browser.
        for args in ({"deltaY": 100, "ctrlKey": True}, {"deltaX": 90, "deltaY": 2}):
            assert rail.evaluate("""(el, args) => el.dispatchEvent(new WheelEvent('wheel',
                {bubbles:true, cancelable:true, ...args}))""", args)
        arrow = page.locator("#next-visual")
        arrow.hover()
        second = rail.locator('[role="tab"]').nth(1).get_attribute("aria-controls")
        page.mouse.wheel(0, 100)
        page.locator("#" + second).wait_for()
        arrow.hover()
        page.mouse.wheel(0, -100)
        page.locator("#dd-shopfronts").wait_for()
        rail.evaluate("el => el.scrollLeft = el.scrollWidth")
        rail.hover()
        top = page.evaluate("scrollY")
        page.mouse.wheel(0, 100)
        page.wait_for_function(f"scrollY > {top}")
    finally:
        page.close()


def check_tide_link(browser, base):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    try:
        page.goto(base + "/")
        page.select_option("#visual-choice", "tides")
        assert page.locator("h1").text_content().strip() == "CoolCode.ca Free Canadian data tools"
        # The optional guide can collapse. The CHS licence notice must remain readable.
        guide = page.locator("#dd-tides .tc-guide")
        notice = page.locator("#dd-tides .chs-notice")
        assert not guide.evaluate("el => el.open")
        assert notice.is_visible() and "His Majesty" in notice.inner_text()
        assert "By Jeffrey Dyer" in page.locator("#dd-tides .dd-proof-links").inner_text()
        assert "made by or for the User Jeffrey Dyer and contains" in notice.locator("q").inner_text()
        assert notice.locator("a").first.get_attribute("href").endswith("/licence-agreement")
        guide.locator("summary").click()
        assert guide.locator("p").first.is_visible()
        guide.locator("summary").click()
        page.emulate_media(media="print")
        assert notice.is_visible()
        page.emulate_media(media="screen")
        page.locator("#tc-coasts").click()
        assert "Vancouver" in page.inner_text("#tc-story")
        assert "4.9" in page.locator(".tc-range").last.inner_text()
        assert "9.6" in page.inner_text("#tc-story") and "3 times" in page.inner_text("#tc-story")
        first = page.locator("#tc-picks select").first
        first.select_option("07735")
        assert "same rounded range" in page.inner_text("#tc-story")
        first.select_option("00490")
        assert "at Vancouver is" in page.inner_text("#tc-story")
        page.locator("#tc-coasts").click()
        assert page.locator("#tc-link").get_attribute("href").endswith("?tide=00270.07735.2026-06-15.88")
        run = page.locator("#tc-run")
        run.click()
        page.wait_for_function("Number(document.querySelector('#tc-slider').value) >= 2")
        run.click()
        assert run.inner_text() == "Resume tides"
        page.fill("#tc-slider", "95")
        run.click()
        page.wait_for_function("document.querySelector('#tc-slider').value === '96'")
        assert run.inner_text() == "Play 24 hours"
        page.select_option("#tc-day", "2026-06-21")
        page.fill("#tc-slider", "37")
        page.locator("#tc-link").click()
        page.wait_for_url("**/tides/?tide=00270.07735.2026-06-21.37")
        page.locator("#tc-play").wait_for()
        assert page.input_value("#tc-slider") == "37"
        assert page.input_value("#tc-day") == "2026-06-21"
        assert page.locator("#tc-picks select").last.input_value() == "07735"
        run.click()
        page.select_option("#visual-choice", "shopfronts")
        assert run.text_content() == "Resume tides"
        assert "tide=" not in page.url
        page.goto(base + "/tides/?tide=bad.07735.2026-06-15.200")
        page.locator("#tc-play").wait_for()
        assert "Halifax" in page.inner_text("#tc-story")
    finally:
        page.close()
