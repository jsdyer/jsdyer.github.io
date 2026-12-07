"""Check personal copy on the homepage and exercise contact, sources and theme controls."""
from playwright.sync_api import expect


def check_personal(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    try:
        page.goto(base + "/")
        expect(page.locator('.byline')).to_have_text("By Jeffrey Dyer")
        expect(page.locator(".project-git")).to_have_attribute("href", "https://github.com/jsdyer/jsdyer.github.io#find-a-tool")
        assert not page.evaluate('performance.getEntriesByType("resource").some(r => r.name.endsWith("/v2/latest/items.json"))')
        page.locator("#why-coolcode summary").press("Enter")
        expect(page.locator("#why-coolcode li")).to_have_count(8)
        expect(page.locator('#why-coolcode a[href="/about/#site-statistics"]')).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#why-coolcode summary").press("Enter")
        expect(page.locator(".dir-card > .dir-code").first).to_be_visible()
        badge = page.locator(".trial-strip").get_by_role("link", name="Made in Canada")
        expect(badge).to_have_attribute("href", "/v2/link/#button-canada")
        page.locator('.byline').click()
        expect(page.locator('#jeffrey')).to_be_visible()
        expect(page.locator('#jeffrey img')).to_have_count(0)
        expect(page.locator('html')).to_have_attribute('data-mode', 'light')
        expect(page.locator('.mast nav a[href="/directory/"]')).to_have_text("Community directory")
        page.locator('.topic-guides summary').press("Enter")
        expect(page.locator('.topic-guides a[href="/topics/developer-and-homelab-tools/"]')).to_be_visible()
        page.locator('.topic-guides summary').press("Enter")
        assert page.locator('#picks li').count() >= 3
        assert page.get_by_role("link", name="Ask Jeffrey", exact=True).get_attribute("href").startswith("mailto:jeffrey@coolcode.ca")
        page.locator('#jeffrey summary').press("Enter")
        expect(page.locator('#jeffrey details a').first).to_be_visible()
        for route in ("", "workbench/", "thanks/", "detours/", "fact-postcards/"):
            page.goto(base + ("/v2/" + route if route else "/"))
            assert bool(page.locator('meta[name=robots][content*="noindex"]').count()) == bool(route)
            assert not page.locator('img[src*="jeffrey"], .notebook-by img').count()
            for mode in ("dark", "classic", "light"):
                page.locator(f'.mode-picker button[value="{mode}"]').click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (route, mode)
        page.goto(base + "/v2/orbit/")
        expect(page.locator('#jeffrey img')).to_have_count(0)
        expect(page.locator('#jeffrey summary')).to_have_text("Why I build these tools")
        page.goto(base + "/v2/thanks/")
        expect(page.get_by_role("heading", name="City of Vancouver Archives")).to_be_visible()
    finally:
        page.close()
