"""After building, run python tests/finder_canada_browser.py [built directory]."""
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def open_catalogue(page):
    toggle = page.locator('cc-finder button[aria-controls="catalogue"]')
    toggle.wait_for()
    assert toggle.get_attribute("aria-expanded") == "false"
    assert not page.locator('cc-finder input').is_visible()
    assert page.locator("cc-finder").bounding_box()["height"] <= 45
    toggle.click()
    assert page.locator('cc-finder input').is_visible()


def check_activities(page, seen, built):
    rows = json.loads((ROOT / "data/experiences.json").read_text())
    by_id = {row["id"]: row for row in rows}
    index = json.loads((built / "assets/tool-finder.json").read_text())
    activities = {href: title for href, title, group, *_ in index if group.startswith("Experience · ")}
    assert activities == {row["href"]: row["name"] for row in rows}
    origin = "https://coolcode.ca"
    group = page.locator("cc-finder .activities")
    page.goto(origin + "/explore/")
    trails = page.locator("option[data-stops]").evaluate_all(
        "items => items.map(o => [o.value, o.textContent, o.dataset.stops.split(' ')])")
    assert trails
    stops = {}
    for slug, title, keys in trails:
        for position, key in enumerate(keys, 1):
            href = by_id[key]["href"]
            assert href not in stops
            stops[href] = (slug, title, position, keys)

    def verify(path, destinations, parent=None):
        seen.clear()
        page.goto(origin + path)
        open_catalogue(page)
        group.wait_for()
        actual = group.locator("a").evaluate_all(
            "links => links.map(a => [a.getAttribute('href'), a.textContent, a.referrerPolicy])")
        expected = [[row["href"], row["name"], "no-referrer"] for row in destinations[:2]]
        document = urlsplit(path).path
        stop = stops.get(document.removesuffix("index.html"))
        if stop:
            slug, title, position, keys = stop
            end = position == len(keys)
            label = ("Trail end · " if end else "Trail ") + f"{position}/{len(keys)}"
            if not end:
                assert expected[0][0] == by_id[keys[position]]["href"]
                expected[0][1] = "Next → " + expected[0][1]
            expected.insert(0, ["/explore/#" + slug, label, "no-referrer"])
            guide = group.locator("a.trail")
            assert guide.get_attribute("aria-label") == label + " · " + title
            assert guide.get_attribute("title") == f"{title} · Stop {position} of {len(keys)}"
        if parent and len(destinations) > 2:
            expected.append(["/explore/#from-" + parent, f"All {len(destinations)} activities →", "no-referrer"])
        else:
            expected.append(["/explore/", "Explore all →", "no-referrer"])
        assert actual == expected, path
        assert page.url == origin + path
        # The preceding page's deferred stylesheet can arrive before navigation.
        # Require exactly one document and check every other request.
        assert seen.count(document) == 1, seen
        assert all(p in (document, "/assets/tool-finder.js", "/assets/tool-finder.css", "/assets/tool-finder-index.js", "/assets/catalogue-marks.css")
                   or p.endswith((".svg", ".png", ".ico")) for p in seen), seen
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path

    page.set_viewport_size({"width": 320, "height": 760})
    families = {}
    for row in rows:
        verify(row["href"] + "?saved=private#example", [by_id[k] for k in row["related"]])
        if row["parent"]:
            key = row["parent"]
            families.setdefault(key, []).append(row)
            # The breadcrumb is the one named link back to this tool.
            back = page.locator(f'cc-finder a[href="/{key}/"]')
            assert back.count() == 1 and back.inner_text().endswith("Home"), row["href"]
    # Open a stop directly, continue by keyboard and return to the correct
    # ordered collection. No query or fragment is copied from the entry page.
    slug, _, keys = trails[0]
    page.goto(origin + by_id[keys[0]]["href"] + "?private#saved")
    open_catalogue(page)
    group.locator("a").nth(1).press("Enter")
    page.wait_for_url(origin + by_id[keys[1]]["href"])
    open_catalogue(page)
    group.locator("a.trail").press("Enter")
    page.wait_for_url(origin + "/explore/#" + slug)
    page.locator("#reset").wait_for()
    cards = page.locator("#experience-list > li:visible")
    assert cards.evaluate_all("items => items.map(item => item.id)") == keys
    for key, entries in families.items():
        verify("/" + key + "/", entries, key)
    parent = max(families, key=lambda key: len(families[key]))
    home = "/" + parent + "/"
    children = families[parent]
    verify(home + "index.html", children, parent)
    assert len(children) > 2
    group.locator("a").last.press("Enter")
    page.wait_for_url(origin + "/explore/#from-" + parent)
    page.locator("#reset").wait_for()
    assert cards.evaluate_all("items => items.map(item => item.id)") == [row["id"] for row in children]
    page.goto(origin + home)
    open_catalogue(page)
    group.wait_for()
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
        open_catalogue(page)
        page.locator("cc-finder").wait_for()
        assert not group.is_visible()


def check(browser, built):
    examples = json.loads((ROOT / "data/finder-canada.json").read_text())
    page = browser.new_page()
    seen = []

    def deliver(route):
        path = urlsplit(route.request.url).path
        seen.append(path)
        if path == "/explore/":
            return route.fulfill(path=built / "explore/index.html")
        if route.request.is_navigation_request():
            optout = "data-no-coolcode-discovery" if route.request.url.endswith("?optout") else ""
            return route.fulfill(content_type="text/html", body=(
                '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                f'<script defer src="/assets/tool-finder.js"></script><main {optout}>Example</main>'))
        if path == "/assets/browser-icons/datasetexplorer.svg":
            return route.fulfill(path=built / path.lstrip("/"))
        if path in ("/assets/tool-finder.js", "/assets/tool-finder.css", "/assets/explore.js", "/assets/explore.css"):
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
            open_catalogue(page)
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
        open_catalogue(page)
        page.locator("cc-finder").wait_for()
        assert not link.is_visible() and page.url == origin + path
    # The icon and the full title used to place the visually hidden Home
    # label beyond the screen on the Singapore dataset search.
    page.goto(origin + "datasetexplorer/singapore/")
    back = page.locator('cc-finder a[href="/datasetexplorer/"]')
    back.locator("img").wait_for()
    assert back.inner_text().endswith("Home")
    for width in (320, 360, 390, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    # Even long tool titles keep the breadcrumb and directory button in one row.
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
    check_activities(page, seen, built)
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        check(pw.chromium.launch(), Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
