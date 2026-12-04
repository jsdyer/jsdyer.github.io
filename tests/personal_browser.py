"""Keep personal copy in the preview and exercise contact, sources and theme controls."""
from playwright.sync_api import expect


def check_personal(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    try:
        page.goto(base + "/")
        assert not page.locator('a[href*="/v2/"]').count()
        page.goto(base + "/v2/")
        expect(page.locator('.byline')).to_have_text("By Jeffrey Dyer")
        badge = page.get_by_role("link", name="Get the Under construction button")
        expect(badge).to_have_attribute("href", "/v2/link/#button-work")
        page.locator('.byline').click()
        expect(page.locator('#jeffrey')).to_be_visible()
        expect(page.locator('#jeffrey img')).to_have_count(0)
        expect(page.locator('html')).to_have_attribute('data-mode', 'light')
        expect(page.locator('.mast a[href="/directory/"]')).to_have_text("Community directory")
        page.locator('.topic-guides summary').press("Enter")
        expect(page.locator('.topic-guides a[href="/topics/developer-and-homelab-tools/"]')).to_be_visible()
        page.locator('.topic-guides summary').press("Enter")
        assert page.locator('#picks li').count() >= 3
        assert page.get_by_role("link", name="Ask Jeffrey", exact=True).get_attribute("href").startswith("mailto:jeffrey@coolcode.ca")
        page.locator('#jeffrey summary').press("Enter")
        expect(page.locator('#jeffrey details a').first).to_be_visible()
        for route in ("", "workbench/", "thanks/", "detours/", "fact-postcards/"):
            page.goto(base + "/v2/" + route)
            assert "noindex" in page.get_attribute('meta[name=robots]', 'content')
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
