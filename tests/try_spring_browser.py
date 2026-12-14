"""Play a season with keyboard, sound disabled and a shared link with a tie."""
from playwright.sync_api import expect


def check_spring(browser, base):
    url = base + "/facts/try/spring/"
    errors = []
    page = browser.new_page(viewport={"width":320, "height":790}, reduced_motion="reduce")
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(url)
        expect(page.locator("#sp-board")).to_be_visible()
        expect(page.locator("#sp-play")).to_be_disabled()
        expect(page.locator("#sp-check")).to_be_disabled()

        def pick(*kinds):
            for kind in kinds:
                page.locator('[data-sign="'+kind+'"]').press("Enter")

        pick("leaf", "leaf", "ice", "frog", "bloom", "leaf")
        expect(page.locator("#sp-check")).to_be_enabled()
        page.locator("#sp-sound").uncheck()
        page.locator("#sp-play").click()
        expect(page.locator("#sp-play")).to_have_text("Stop")
        page.locator("#sp-check").click()
        expect(page.locator("#sp-score")).to_contain_text("All four")
        expect(page.locator("#sp-play")).to_have_text("Play dates")
        expect(page.locator("#sp-status")).to_contain_text("27.5 days")
        expect(page.locator("#sp-ledger a")).to_have_count(4)
        assert "name=Spring+Peeper" in page.locator("#sp-ledger a").nth(1).get_attribute("href")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#sp-place").select_option("MB-2002")
        page.locator("#sp-round").select_option("19")
        assert page.url.endswith("#MB-2002-19")
        page.reload()
        expect(page.locator("#sp-place")).to_have_value("MB-2002")
        expect(page.locator("#sp-round")).to_have_value("19")
        pick("bloom", "frog", "ice", "leaf")
        page.locator("#sp-check").click()
        expect(page.locator("#sp-score")).to_contain_text("All four in order! Tied")
        assert "place=MB&year=2002" in page.locator("#sp-record").get_attribute("href")
        page.locator("#sp-reset").click()
        expect(page.locator("#sp-result")).to_be_hidden()
        page.locator("#sp-next").click()
        assert not page.url.endswith("#MB-2002-19")
        assert not errors, errors
    finally:
        page.close()
