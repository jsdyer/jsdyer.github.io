"""Check lazy local discovery independently of the tool result count."""
from playwright.sync_api import expect


def check_discovery(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    requests = []
    page.on("request", lambda r: requests.append(r.url) if "/assets/discovery." in r.url and ".json" in r.url else None)
    try:
        page.goto(base + "/shopfronts/")
        assert not requests
        # Switching the visual changes the address before the index is first needed.
        page.locator("#visual-choice").select_option("maps")
        page.locator("#tool-search").fill("Halifax")
        panel = page.locator("#discovery")
        expect(panel).to_be_visible()
        assert len(requests) == 1 and "?" not in requests[0]
        assert panel.locator("h4").count() == 5
        page.locator("#discovery-jump a").click()
        expect(panel).to_be_in_viewport()
        panel.locator("summary").first.click()
        expect(panel.locator("details[open] a").first).to_be_visible()
        for mode in ("light", "dark", "classic"):
            page.locator(f'.mode-picker button[value="{mode}"]').click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for query, url in [("Lighthouse trick", "/perspective/"),
                           ("roof runoff litres", "/rainbarrel/#"),
                           ("Iqaluit egg price chart", "/datadrawer/?card=iqaluit-eggs")]:
            page.locator("#directory-query").fill(query)
            expect(panel.locator(f'a[href^="{url}"]').first).to_be_visible()
        page.locator("#directory-query").fill("Hálifax Municipal Archives")
        expect(panel.locator('a[href="/directory/#halifax-municipal-archives"]')).to_be_visible()
        page.locator("#directory-query").fill("Spryfield Williams Lake")
        expect(panel.locator('a[href="/facts/lakes/#lakes-williams-step"]')).to_be_visible()
        page.locator("#directory-query").fill("Shubenacadie Sam")
        expect(panel.locator('a[href="/field-notes/shubenacadie-sam-six-weeks-of-weather/"]')).to_be_visible()
        page.locator("#directory-reset").click()
        expect(panel).to_be_hidden()
        expect(page.locator("#discovery-jump")).to_be_hidden()
        assert len(requests) == 1

        page.locator("#tool-search").fill("Porter")
        first = page.locator("#directory-results li").first
        expect(first.locator('a[href$="/strikewatch/porter-airlines/"]')).to_be_visible()
        for query, path in (("Canada Post strike", "canada-post"), ("Canada Post strike history", "history"),
                            ("WestJet strike", "westjet"), ("past Canadian strikes", "history")):
            page.locator("#directory-query").fill(query)
            expect(first.locator(f'a[href$="/strikewatch/{path}/"]')).to_be_visible()
        for query, path in (("PowerSchool breach", "cases/powerschool"), ("Interac data breach", "cases/interac"),
                            ("Bell breach", "cases/bell"), ("offline backups", "protect"),
                            ("OPC breach reports", "opc"), ("RROSH", "opc"),
                            ("notification compliance", "opc"), ("PowerSchool breach reports", "cases/powerschool")):
            page.locator("#directory-query").fill(query)
            expect(first.locator(f'a[href$="/breachledger/{path}/"]')).to_be_visible()
        page.locator("#directory-reset").click()

        for query in ("Little Narrows", "Englishtown ferry", "Tancook Island"):
            page.locator("#directory-query").fill(query)
            expect(panel.locator('a[href="/ferryrecord/nova-scotia/"]').first).to_be_visible()
            expect(page.locator('#directory-results h3 a[href$="/ferryrecord/"]').first).to_be_visible()
        page.locator("#directory-reset").click()

        # A missing index must leave tool results usable and retryable.
        page.route("**/assets/discovery.*.json", lambda route: route.abort(), times=1)
        page.goto(base + "/orbit/")
        page.locator("#directory-query").fill("Halifax")
        expect(page.locator("#discovery-jump")).to_contain_text("Tool search still works")
        expect(page.locator("#directory-results")).to_contain_text("Halifax")
        page.locator("#directory-query").fill("Halifax Municipal Archives")
        expect(panel).to_be_visible()
    finally:
        page.close()
