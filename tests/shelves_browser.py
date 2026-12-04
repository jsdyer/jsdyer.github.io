"""Check real catalogue destinations and legacy bookmarks on the preview."""
from playwright.sync_api import expect


def check_shelves(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    try:
        page.goto(base + "/v2/#workbench")
        expect(page.locator("#directory-heading")).to_be_in_viewport()
        links = page.locator("#example-questions li:visible a")
        expect(links).to_have_count(4)
        first = links.all_text_contents()
        page.locator("#more-questions").click()
        expect(links).to_have_count(4)
        assert first != links.all_text_contents()
        for mode in ("light", "dark", "classic"):
            page.locator(f'.mode-picker button[value="{mode}"]').click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(base + "/v2/orbit/#run")
        expect(page.locator("#run pre")).to_be_visible()
        expect(page.locator(".latest-stories article")).to_have_count(2)
        page.goto(base + "/v2/#field-kit")
        expect(page.locator("#directory-topic")).to_have_value("field-kit")
        expect(page.locator("#directory-heading")).to_be_in_viewport()
        page.goto(base + "/v1/#install")
        expect(page.locator("#install-heading")).to_be_in_viewport()
        expect(page.locator(".computer")).to_have_count(1)
    finally:
        page.close()
