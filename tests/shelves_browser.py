"""Check real catalogue destinations and legacy bookmarks on the preview."""
from playwright.sync_api import expect


def check_shelves(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    try:
        # The chart feed is published by another repository. Exercise a full
        # rotation offline, including the link to the exact illustrated series.
        cards = [dict(slug=slug, game=slug=="first", title=slug, label="Units", note="Read the dates",
                      topic="Space", range="1900–2000", fact="A dated reading",
                      source="https://example.org/data", publisher="Example",
                      terms="Terms", licence="https://example.org/terms")
                 for slug in ("first", "second")]
        def charts(route):
            if route.request.url.endswith("front.json"):
                route.fulfill(json=cards)
            else:
                route.fulfill(content_type="image/svg+xml",
                              body='<svg xmlns="http://www.w3.org/2000/svg" width="540" height="260"/>')
        page.route("**/datadrawer/feed/*", charts)
        page.goto(base + "/#workbench")
        expect(page.locator("#directory-heading")).to_be_in_viewport()
        puzzle = page.locator(".solar-guess")
        expect(puzzle).to_have_count(1)
        expect(puzzle.locator("details p")).to_be_hidden()
        puzzle.locator("summary").press("Enter")
        expect(puzzle.locator("details p")).to_contain_text("B is solar")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        expect(page.locator(".quick-puzzles a")).to_have_count(3)
        links = page.locator("#example-questions li:visible a")
        expect(links).to_have_count(4)
        first = links.all_text_contents()
        kinds = links.locator("small").all_text_contents()
        assert sum(label.startswith("Open tool") for label in kinds) == 2
        assert any(label.startswith("Read answer") for label in kinds)
        assert any(label.startswith("Read fact") for label in kinds)
        assert len(set(links.evaluate_all("(rows) => rows.map(a => a.href)"))) == 4
        page.locator("#more-questions").click()
        expect(links).to_have_count(4)
        assert first != links.all_text_contents()
        pool = page.locator("#question-pool").evaluate("node => JSON.parse(node.textContent)")
        total = sum(len(rows) for rows in pool.values())
        expect(page.locator('#homelab a[href="/facts/questions/"]')).to_contain_text(str(total))
        # A complete rotation should be reachable even when pool sizes differ.
        turns = max(len(pool["answer"]), len(pool["fact"]), (len(pool["tool"]) + 1) // 2)
        seen = page.evaluate("""turns => {
          const titles = new Set();
          for (let i = 0; i < turns; i++) {
            const links = [...document.querySelectorAll('#example-questions li a')];
            if (new Set(links.map(a => a.href)).size !== 4) throw Error('Repeated destination');
            links.forEach(a => titles.add(a.querySelector('strong').textContent));
            document.querySelector('#more-questions').click();
          }
          return [...titles];
        }""", turns)
        assert set(seen) == {row[2] for rows in pool.values() for row in rows}
        for mode in ("light", "dark", "classic"):
            page.locator(f'.mode-picker button[value="{mode}"]').click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#drawer-print").scroll_into_view_if_needed()
        turn = page.locator("#another-print")
        expect(turn).to_be_visible()
        first_chart = page.locator("#open-print").get_attribute("href")
        def check_draw_link():
            play=page.locator("#play-print")
            if page.locator("#open-print").get_attribute("href").endswith("=first"):
                expect(play).to_be_visible()
                expect(play).to_have_attribute("href","/datadrawer/play/?mode=draw&card=first")
            else:
                expect(play).to_be_hidden()
        check_draw_link()
        turn.click()
        expect(page.locator("#open-print")).not_to_have_attribute("href", first_chart)
        check_draw_link()
        expect(page.locator("#drawer-picture h3 a")).to_have_attribute(
            "href", page.locator("#open-print").get_attribute("href"))
        expect(page.locator('#data-drawer a[href*="via=tools"]')).to_have_count(0)
        expect(page.locator('#data-drawer header a[href="/datadrawer/?stream=1"]')).to_be_visible()
        expect(page.locator('#site-feed a[href="/feed/?item=chart-radar"]')).to_be_visible()
        expect(page.locator(".drawer-search")).to_have_attribute("action", "/datadrawer/")
        expect(page.locator('.drawer-note a[href="/datadrawer/?guess=1"]')).to_be_visible()
        game = page.locator("#data-drawer [data-ending]")
        game.scroll_into_view_if_needed()
        game.locator("select").select_option("winter")
        game.locator("input").press("End")
        game.locator(".end-reveal").click()
        expect(game.locator('[role="status"]')).to_contain_text("16%")
        expect(game.locator('a[href*="/facts/data-drawer/#drawer-winter"]')).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator(".drawer-years input[name=first]").fill("1985")
        assert page.locator(".drawer-years").get_attribute("action") == "/datadrawer/yearbook/"
        page.goto(base + "/facts/questions/")
        expect(page.locator(".reader-question")).to_have_count(total)
        expect(page.locator(".tool-question")).to_have_count(len(pool["tool"]))
        page.goto(base + "/orbit/#run")
        expect(page.locator("#run pre")).to_be_visible()
        expect(page.locator(".latest-stories article")).to_have_count(2)
        page.goto(base + "/#field-kit")
        expect(page.locator("#directory-topic")).to_have_value("field-kit")
        expect(page.locator("#directory-heading")).to_be_in_viewport()
        page.goto(base + "/v1/#install")
        expect(page.locator("#install-heading")).to_be_in_viewport()
        expect(page.locator(".computer")).to_have_count(1)
    finally:
        page.close()
