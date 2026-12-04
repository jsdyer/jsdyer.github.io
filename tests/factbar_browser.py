"""Keep evidence and publisher links paired as the V2 fact changes."""
from playwright.sync_api import expect


def check_factbar(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    try:
        bank = {r["permalink"]: r for r in page.request.get(base + "/facts/bank.json").json()}
        page.goto(base + "/v2/orbit/")
        bar = page.locator(".factbar")
        button = bar.get_by_role("button", name="Another fact")
        expect(button).to_be_visible()
        seen = set()
        for mode in ("light", "dark", "classic"):
            page.locator(f'.mode-picker button[value="{mode}"]').click()
            button.press("Enter")
            proof = bar.locator(".factbar-proof")
            row = bank[proof.get_attribute("href")]
            assert bar.locator(".factbar-card").get_attribute("href").endswith("fact=" + row["id"])
            assert row["topic"] not in seen
            seen.add(row["topic"])
            expect(proof).to_contain_text(row["fact"])
            expect(bar.locator(".factbar-source")).to_have_attribute("href", row["source"])
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        bar.get_by_role("button", name="Hide this fact").click()
        expect(bar).to_have_count(0)
        expect(page.locator("main")).to_be_focused()
    finally:
        page.close()

    page = browser.new_page(java_script_enabled=False)
    try:
        page.goto(base + "/v2/")
        row = bank[page.locator(".factbar-proof").get_attribute("href")]
        expect(page.locator(".factbar-source")).to_have_attribute("href", row["source"])
        expect(page.locator(".factbar button:visible")).to_have_count(0)
    finally:
        page.close()
