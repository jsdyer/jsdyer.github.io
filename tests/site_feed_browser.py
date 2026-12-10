"""Exercise the hub independently of the public project sites."""

import re
from playwright.sync_api import expect


def check_feed(browser, base):
    page = browser.new_page(
        viewport={"width": 320, "height": 820}, reduced_motion="reduce"
    )
    errors = []
    evidence = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script(
        "Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})"
    )

    def route(r):
        u = r.request.url
        if "/feed/evidence/" in u:
            evidence.append(u)
            if len(evidence) == 1:
                return r.fulfill(status=503, body="Temporarily unavailable")
        if not u.startswith(base + "/") or r.request.method != "GET":
            return r.abort()
        if "/datadrawer/feed/index.json" in u:
            return r.fulfill(
                json={
                    "groups": {
                        "demo": {
                            "publicSource": True,
                            "name": "Demo",
                            "topic": "Testing",
                            "publisher": "Example",
                            "url": "https://example.org/table",
                            "rate": "year",
                        }
                    },
                    "cards": [
                        {
                            "k": "demo",
                            "slug": "example",
                            "id": "one",
                            "title": "Test series",
                            "words": "test",
                            "featured": True,
                        }
                    ],
                }
            )
        if u.endswith("/example.json"):
            return r.fulfill(
                json=dict(
                    slug="example",
                    label="Number",
                    range="2001–02",
                    points=[["2001-01", 2], ["2002-01", 4]],
                    pos=[[10, 100], [500, 30]],
                    legend=[],
                    unit="items",
                    record="?drawer=demo",
                    fact="Two years",
                )
            )
        if "/sciencearcade/pictures/" in u or u.endswith("/example.svg"):
            return r.fulfill(
                content_type="image/svg+xml",
                body='<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"/>',
            )
        if u.endswith("/datadrawer/feed-card.mjs"):
            return r.fulfill(status=404, body="Optional project module absent")
        return r.continue_()

    page.route("**/*", route)
    url = base + "/feed/"
    first = page.locator("#cards article").first
    try:
        page.goto(url)
        expect(first.locator("h2")).to_be_visible()
        expect(page.locator("#count")).not_to_contain_text("loading")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        for n in (12, 18, 24):
            page.locator("#more").evaluate("e=>e.scrollIntoView()")
            page.wait_for_function(
                "n=>document.querySelectorAll('#cards article').length>=n", arg=n
            )
        # Keep More inside the loading margin across successive batches.
        # There may be no new intersection edge when someone scrolls quickly.
        page.evaluate("""() => {
            const grid = document.getElementById("cards");
            const follow = () => {
                if (grid.children.length >= 42) observer.disconnect();
                else document.getElementById("more").scrollIntoView();
            };
            const observer = new MutationObserver(follow);
            observer.observe(grid, {childList: true});
            follow();
        }""")
        page.wait_for_function("document.querySelectorAll('#cards article').length >= 42")
        ids = page.locator("#cards article").evaluate_all(
            "rows=>rows.map(x=>x.dataset.id)"
        )
        assert len(ids) == len(set(ids))
        assert page.locator("#cards h2").count() < 15
        page.click("#filters")
        page.click("#pause")
        page.locator("#types button").filter(has_text="Facts & quizzes").click()
        first.locator(".answers button").first.click()
        expect(first.locator(".result")).to_be_visible()
        first.locator(".save").click()
        page.click("#filters")
        page.locator("#types button").filter(has_text="Saved").click()
        expect(page.locator("#cards article")).to_have_count(1)
        page.reload()
        expect(first.locator(".save")).to_have_attribute("aria-pressed", "true")
        page.goto(url + "?kind=charts")
        page.locator("#breakdown summary").click()
        page.select_option("#dimension", "publisher")
        page.locator("#groups button").filter(has_text="Example").click()
        expect(page.locator("#picks")).to_contain_text("Example")
        assert "publisher=Example" in page.url
        page.reload()
        expect(page.locator("#count")).to_contain_text("1 matching")
        page.locator("#breakdown summary").click()
        page.select_option("#dimension", "collection")
        page.locator("#groups button").filter(has_text="Demo").click()
        expect(page.locator("#picks button")).to_have_count(2)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.go_back()
        expect(page.locator("#picks button")).to_have_count(1)
        page.locator("#picks button").click()
        expect(page.locator("#picks button")).to_have_count(0)
        slider = first.locator("input[type=range]")
        slider.press("End")
        expect(first.locator("output")).to_contain_text("2002")
        expect(first.locator(".go")).to_have_attribute("href", re.compile("at=2002-01"))
        page.goto(url + "?sources=public&kind=facts&item=fact-ages-terrace-tie")
        expect(page.locator("#publicOnly")).to_have_attribute("aria-pressed", "true")
        expect(first.locator(".publisher")).to_have_attribute(
            "href", re.compile(r"^https://www150\.statcan\.gc\.ca/")
        )
        expect(first.locator(".share")).to_have_attribute(
            "href", re.compile("sources=public&item=fact-ages-terrace-tie")
        )
        assert not evidence
        proof = first.locator(".factEvidence")
        summary = proof.locator("summary")
        summary.click()
        expect(proof.locator("a")).to_have_attribute("href", re.compile("/facts/ages/"))
        summary.click()
        summary.click()
        expect(proof.locator("dd").first).to_have_text(
            "3,564 aged 0–14 · 3,564 aged 65+"
        )
        expect(proof).to_contain_text("3,800 pairs")
        expect(proof.locator("a").last).to_have_attribute(
            "href", re.compile("age-estimates.json")
        )
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.click("#publicOnly")
        expect(page.locator("#publicOnly")).to_have_attribute("aria-pressed", "false")
        page.go_back()
        expect(page.locator("#publicOnly")).to_have_attribute("aria-pressed", "true")
        expect(proof.locator("dd").first).to_be_visible()
        page.goto(url + "?sources=public&item=tool-census-lens")
        expect(page.locator("#notice")).to_contain_text("no longer in this selection")
        assert not page.locator('#cards [data-id="tool-census-lens"]').count()
        page.goto(url + "?item=tool-census-lens")
        first.locator(".example a").click()
        expect(first.locator(".factEvidence")).to_be_visible()
        page.goto(base + "/feeed/?item=science-clocks&step=0#stream")
        expect(page).to_have_url(url + "?item=science-clocks&step=0#stream")
        expect(first.locator(".dial").last).to_have_text("10.00")
        expect(first.locator(".readings a").first).to_have_attribute(
            "href", re.compile("einstein-online")
        )
        first.locator("input[type=range]").press("End")
        expect(first.locator(".dial").last).to_have_text("0.45")
        first.locator(".share").focus()
        assert "step=999" in first.locator(".share").get_attribute("href")
        page.goto(url + "?item=cabinet-lake")
        first.locator("input").press("End")
        expect(first.locator("output")).to_contain_text("11.5")
        page.set_viewport_size({"width": 1220, "height": 850})
        page.fill("#query", "no such feed record zzxx")
        expect(page.locator("#end")).to_be_visible()
        page.click("#reset")
        page.locator("#types button").filter(has_text="Tools").first.click()
        expect(first.locator(".go")).to_be_visible()
        page.locator("#breakdown summary").click()
        page.locator("#groups button").first.click()
        expect(page.locator("#picks")).to_contain_text("Subject")
        page.goto(url + "?kind=visuals")
        target = page.locator("#cards article").nth(3)
        target.evaluate("e=>e.scrollIntoView()")
        target.locator("h2").wait_for()
        ident = target.get_attribute("data-id")
        page.goto(url + "?kind=news")
        page.go_back()
        expect(target).to_have_attribute("data-id", ident)
        expect(target).to_be_in_viewport()
        page.route("**/datadrawer/feed/index.json", lambda r: r.abort())
        page.goto(url + "?kind=tools")
        expect(page.locator("#notice")).to_contain_text("Other collections")
        expect(first.locator(".go")).to_be_visible()
        assert not errors, errors
    finally:
        page.close()
