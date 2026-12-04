"""Keep personal copy in the preview and exercise contact, sources and theme controls."""
from playwright.sync_api import expect


def check_personal(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    try:
        page.goto(base + "/")
        assert not page.locator('a[href*="/v2/"]').count()
        page.goto(base + "/v2/")
        page.locator('.byline').click()
        expect(page.locator('#jeffrey')).to_be_visible()
        assert page.locator('#jeffrey img').evaluate("img => img.naturalWidth > 0")
        assert page.locator('#picks li').count() >= 3
        assert page.get_by_role("link", name="Ask Jeffrey", exact=True).get_attribute("href").startswith("mailto:jeffrey@coolcode.ca")
        page.locator('#jeffrey summary').press("Enter")
        expect(page.locator('#jeffrey details a').first).to_be_visible()
        for route in ("", "workbench/", "thanks/", "detours/", "fact-postcards/"):
            page.goto(base + "/v2/" + route)
            assert "noindex" in page.get_attribute('meta[name=robots]', 'content')
            for mode in ("dark", "classic", "light"):
                page.locator(f'.mode-picker button[value="{mode}"]').click()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (route, mode)
        page.goto(base + "/v2/orbit/")
        expect(page.locator('#jeffrey img')).to_be_visible()
        assert page.locator('#jeffrey img').evaluate("img => img.naturalWidth > 0")
    finally:
        page.close()
