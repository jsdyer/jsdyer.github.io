"""Check the postmark challenge with keyboard controls and no-script fallback."""
from playwright.sync_api import expect


def check_postmark(browser, base):
    url = base + "/facts/try/postmark/"
    page = browser.new_page(viewport={"width": 320, "height": 800}, reduced_motion="reduce")
    try:
        page.goto(url)
        expect(page.locator("#pm-reference")).to_contain_text("May 15, 1911")
        buttons = page.locator("#pm-trays button")
        buttons.last.press("Enter")
        expect(page.locator("#pm-verdict")).to_contain_text("You got it!")
        expect(page.locator("#pm-why")).to_contain_text("Murrayville")
        expect(page.locator("#pm-proof")).to_have_attribute(
            "href", "/postmarkplaces/#names?a=station-innes&b=station-prairie&day=1911-05-16")
        buttons.first.press("Enter")
        expect(page.locator("#pm-verdict")).to_contain_text("You got it!")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#pm-next").click()
        expect(page.locator("#pm-score")).to_contain_text("Pair 2")
        expect(page.locator("#pm-title")).to_be_focused()
    finally:
        page.close()
    plain = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 800})
    try:
        plain.goto(url)
        expect(plain.locator(".pm-static")).to_contain_text("Murrayville")
        plain.locator("#pm-ledger summary").click()
        expect(plain.locator("#pm-ledger")).to_contain_text("matches B.")
        assert plain.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        plain.close()
