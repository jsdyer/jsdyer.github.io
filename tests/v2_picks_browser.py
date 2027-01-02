"""Exercise both homepage layouts against the same saved V2 choices."""
from urllib.parse import urlsplit
from playwright.sync_api import expect


def check_v2_picks(browser, base):
    context = browser.new_context(viewport={"width": 320, "height": 800})
    config = dict(opening="orbit", shortcuts=["lakes", "missing", "oil"],
                  tools=["nightfinder", "switchboard", "priceatlas", "retired"])
    try:
        context.route("**/assets/service.mjs*", lambda route: route.fulfill(
            content_type="text/javascript", body='export const SERVICE = "https://collector.test";'))
        for endpoint in ("https://intake.coolcode.ca/poll", "https://collector.test/poll"):
            context.route(endpoint, lambda route: route.fulfill(
                headers={"Access-Control-Allow-Origin": "*"},
                json={"active": None, "settings": {}, "v2": config}))
        page = context.new_page()
        page.goto(base + "/")
        expect(page.locator("#visual-choice")).to_have_value("orbit")
        links = page.locator("#v2-picks a")
        expect(links).to_have_count(2)
        assert [urlsplit(a.get_attribute("href")).path for a in links.all()] == ["/nightfinder/", "/priceatlas/"]
        shortcuts = page.locator(".new-exhibits a")
        expect(shortcuts).to_have_count(2)
        assert [a.get_attribute("href") for a in shortcuts.all()] == ["/lakes/", "/oil/"]
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        shortcuts.first.click()
        expect(page.locator("#visual-choice")).to_have_value("lakes")
        page.go_back()
        expect(page.locator("#visual-choice")).to_have_value("orbit")
        config.update(shortcuts=["buoytrail", "lakes"])
        page.goto(base + "/")
        expect(page.locator('.new-exhibits a[href="/buoytrail/"]')).to_be_visible()
        expect(page.locator('.fresh-visuals a[href="/buoytrail/"]')).to_be_hidden()
        expect(page.locator('.fresh-visuals a:visible')).to_have_count(3)
        config.update(shortcuts=[], tools=[])
        page.goto(base + "/oil/")
        expect(page.locator(".new-exhibits")).to_be_hidden()
        expect(page.locator("#v2-picks")).to_be_hidden()
        expect(page.locator("#visual-choice")).to_have_value("oil")
        for path in ("/", "/v1/"):
            page.goto(base + path)
            expect(page.locator(".cc-poll-status")).to_contain_text("Voting is closed")
            picks = page.locator("#v2-picks")
            if path == "/":
                expect(picks).to_have_count(1)
                expect(picks).to_be_hidden()
            else:
                expect(picks).to_have_count(0)
    finally:
        context.close()
