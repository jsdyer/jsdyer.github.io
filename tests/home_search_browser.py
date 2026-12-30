"""Check the combined search field on the production origin without contacting it."""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect


def check_experiences(page):
    directory = page.locator('#directory')
    search = directory.locator('#directory-query')
    titles = directory.locator('.dir-card h3 a')
    picks = directory.locator('.dir-picks')
    old_web = "/topics/what-happened-to-old-websites/"
    expect(picks.locator('a[href="/explore/"]')).to_be_visible()
    expect(picks.locator(f'a[href="{old_web}"]')).to_have_text("Old Web Explorer")
    directory.locator('[data-mode="experiences"]').click()
    expect(picks).to_be_hidden()
    expect(directory.locator('#directory-status')).to_contain_text("experiences")
    expect(directory.locator('.dir-badge')).to_have_count(4)
    search.fill("Birthday Radio")
    expect(titles.first).to_have_attribute("href", "/skygeometry/starlisten/")
    expect(directory.locator('.dir-more a[href="/explore/#trail-radio"]').first).to_be_visible()
    page.select_option('#directory-topic', 'media')
    search.fill("dial-up simulator")
    expect(titles.first).to_have_attribute("href", old_web)
    page.select_option('#directory-topic', 'places')
    expect(directory.locator('#directory-empty')).to_be_visible()
    search.fill("Trailglass")
    expect(titles.first).to_have_attribute("href", "/trailglass/route-fold/")
    expect(directory.locator('.dir-more a[href="/explore/#make"]')).to_be_visible()
    directory.locator('[data-mode="install"]').click()
    expect(directory.locator('.dir-badge')).to_have_count(0)
    # A new global search resets both subject and mode, and opens the activity directly.
    page.locator('#tool-search').fill("Receipt Time Machine")
    page.locator('#home-search button').click()
    expect(titles.first).to_have_attribute("href", "/priceatlas/receipt-time-machine/")
    directory.locator('#directory-reset').click()
    expect(search).to_be_focused()
    expect(picks).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_home_search(browser):
    built = Path(__file__).resolve().parents[1] / "dist"
    page = browser.new_page(viewport={"width": 390, "height": 844})
    requests = []
    errors = []

    def serve(route):
        url = urlsplit(route.request.url)
        requests.append(route.request.url)
        if url.netloc != "coolcode.ca":
            return route.abort()
        path = built / url.path.lstrip("/")
        if path.is_dir():
            path = path / "index.html"
        if not path.is_file():
            return route.abort()
        return route.fulfill(path=path)

    page.route("**/*", serve)
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        page.goto("https://coolcode.ca/")
        field = page.locator("#tool-search")
        results = page.locator("#home-search #matches")
        expect(field).to_be_in_viewport()
        expect(page.locator("cc-finder")).to_have_count(0)
        assert not any("tool-finder-index" in url for url in requests)
        page.keyboard.press("Control+k")
        expect(field).to_be_focused()
        expect(results.locator("li")).to_have_count(5)
        # A former product name should go straight to the corresponding section.
        for name, path in (
            ("Calendar Repair", "clockchanges/calendarrepair"),
            ("Label Compare", "maplelabel/labelcompare"),
            ("Money Playground", "subscriptionaudit/moneyplayground"),
            ("Ticker Check", "marketshadows/tickercheck"),
            ("Tracker X-Ray", "headerautopsy/trackerxray"),
        ):
            field.fill(name)
            expect(results.locator("li a").first).to_have_attribute("href", f"https://coolcode.ca/{path}/")
        field.fill("charityflwos")
        first = results.locator("li a").first
        expect(first).to_have_attribute("href", "https://coolcode.ca/charityflows/")
        field.press("ArrowDown")
        expect(first).to_be_focused()
        first.press("Escape")
        expect(results).to_be_hidden()
        expect(field).to_be_focused()
        assert not any("charityflwos" in url for url in requests)
        page.locator('#directory [data-mode="install"]').click()
        field.fill("grocery prices")
        expect(first).to_have_attribute("href", "https://coolcode.ca/priceatlas/")
        expect(results.locator('a[href="https://coolcode.ca/prices/"]')).to_be_visible()
        field.fill("daycare")
        page.locator("#home-search button").click()
        expect(results).to_be_hidden()
        expect(page.locator("#directory-heading")).to_be_focused()
        expect(page.locator("#directory-query")).to_have_value("daycare")
        expect(page.locator(".dir-card h3 a").first).to_have_text("Care Compass")
        page.locator("#directory-reset").click()
        check_experiences(page)
        expect(page.locator(".dir-card")).to_have_count(4)
        notes = page.locator(".dir-card .dir-notes").first
        notes.locator("summary").press("Enter")
        page.locator("#directory-more").click()
        expect(page.locator(".dir-card")).to_have_count(16)
        expect(notes).to_have_attribute("open", "")
        expect(page.locator(".dir-card h3 a").nth(4)).to_be_focused()
        expect(page.locator("#directory-status")).to_contain_text("1–16")
        page.locator("#directory-all").click()
        total = page.locator("#directory-data").evaluate("""node => {
            const {tools, experiences} = JSON.parse(node.textContent);
            return tools.length + experiences.length;
        }""")
        expect(page.locator(".dir-compact li")).to_have_count(total)
        letters = page.locator("#directory-letters")
        letters.get_by_role("button", name="P", exact=True).press("Enter")
        assert page.evaluate("document.activeElement.textContent.startsWith('P')")
        expect(page.locator(".dir-shortcuts")).to_be_in_viewport()
        page.locator("#directory-query").fill("Receipt Time Machine")
        expect(page.locator('.dir-compact a[href="/priceatlas/receipt-time-machine/"]')).to_be_visible()
        expect(letters).to_be_hidden()
        page.locator("#directory-reset").click()
        page.locator('[data-layout="cards"]').click()
        expect(page.locator(".dir-card")).to_have_count(4)
        page.locator(".more-nav summary").click()
        expect(page.locator('.more-nav [href="/v1/"]')).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator(".more-nav summary")).to_be_focused()
        initial = page.locator("#visual-choice").input_value()
        page.locator("#shuffle-visual").click()
        expect(page.locator("#visual-choice")).not_to_have_value(initial)
        page.go_back()
        expect(page.locator("#visual-choice")).to_have_value(initial)
        assert not errors, errors
    finally:
        page.close()
