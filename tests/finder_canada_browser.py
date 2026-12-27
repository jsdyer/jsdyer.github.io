"""After building, run python tests/finder_canada_browser.py [built directory]."""
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check_activities(page, seen):
    rows = json.loads((ROOT / "data/experiences.json").read_text())
    by_id = {row["id"]: row for row in rows}
    origin = "https://coolcode.ca"
    group = page.locator("cc-finder .activities")

    def verify(path, destinations):
        seen.clear()
        page.goto(origin + path)
        group.wait_for()
        actual = group.locator("a").evaluate_all(
            "links => links.map(a => [a.getAttribute('href'), a.textContent, a.referrerPolicy])")
        expected = [[row["href"], row["name"], "no-referrer"] for row in destinations]
        assert actual == expected + [["/explore/", "Explore all →", "no-referrer"]], path
        assert page.url == origin + path
        assert all(p in ("/assets/tool-finder.js", "/assets/tool-finder.css") or p.endswith((".svg", ".png", ".ico"))
                   for p in seen[1:]), seen
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path

    page.set_viewport_size({"width": 320, "height": 760})
    for row in rows:
        verify(row["href"] + "?saved=private#example", [by_id[k] for k in row["related"]])
    parent = next(row["parent"] for row in rows if row["parent"])
    home = "/" + parent + "/"
    children = [row for row in rows if row["parent"] == parent]
    verify(home, children[:2])
    page.evaluate("location.hash='personal'")
    group.wait_for(state="hidden")
    page.go_back()
    group.wait_for()
    group.locator("a").first.press("Enter")
    assert page.url == origin + children[0]["href"]
    page.set_viewport_size({"width": 1280, "height": 800})
    verify(children[0]["href"] + "index.html", [by_id[k] for k in children[0]["related"]])
    for path in (home + "?saved=private", children[0]["href"] + "details/", children[0]["href"] + "?optout"):
        page.goto(origin + path)
        page.locator("cc-finder").wait_for()
        assert not group.is_visible()


def check(browser, built):
    examples = json.loads((ROOT / "data/finder-canada.json").read_text())
    page = browser.new_page()
    seen = []

    def deliver(route):
        path = urlsplit(route.request.url).path
        seen.append(path)
        if route.request.is_navigation_request():
            optout = "data-no-coolcode-discovery" if route.request.url.endswith("?optout") else ""
            return route.fulfill(content_type="text/html", body=(
                '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                f'<script defer src="/assets/tool-finder.js"></script><main {optout}>Example</main>'))
        if path in ("/assets/tool-finder.js", "/assets/tool-finder.css"):
            return route.fulfill(path=built / path.lstrip("/"))
        route.abort()

    page.route("**/*", deliver)
    origin = "https://coolcode.ca/"
    link = page.locator("cc-finder .canada a")
    for width in (320, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        for key, (label, href) in examples.items():
            seen.clear()
            page.goto(origin + key + "/")
            link.wait_for()
            assert link.inner_text() == label
            assert link.get_attribute("href") == href
            assert link.get_attribute("referrerpolicy") == "no-referrer"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not any(p.endswith(".json") or p == href for p in seen)
            page.evaluate("location.hash='record'")
            link.wait_for(state="hidden")
            page.go_back()
            link.wait_for()
            link.press("Enter")
            assert page.url == origin.rstrip("/") + href
            assert link.count() == 0
    for path in ("missionmedia/?q=mars", "missionmedia/#saved", "bankrates/"):
        page.goto(origin + path)
        page.locator("cc-finder").wait_for()
        assert not link.is_visible() and page.url == origin + path
    # Long tool titles can wrap, but leave the site name intact on both sides
    # of the breakpoint where the search box moves beside the breadcrumb.
    page.goto(origin + "processinghistory/#permit-volume")
    brand = page.locator('cc-finder nav a[href="/"]')
    brand.wait_for()
    for width in (320, 375, 621, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        assert brand.evaluate("""a => {
            const text = document.createRange();
            text.selectNodeContents(a);
            return text.getClientRects().length === 1;
        }"""), width
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    check_activities(page, seen)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        check(pw.chromium.launch(), Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
