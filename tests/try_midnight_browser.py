"""Reader controls work offline, including for readers on the other side of the date line."""
from playwright.sync_api import expect


def check_midnight(browser, base):
    url = base.rstrip("/") + "/facts/try/midnight/"
    for width, zone in [(320,"Pacific/Auckland"), (390,"America/Halifax"), (1200,"America/Vancouver")]:
        page = browser.new_page(viewport={"width": width,"height": 844}, timezone_id=zone)
        try:
            page.goto(url)
            dial = page.locator('#cc-dial')
            result = page.locator('#cc-result')
            expect(dial).to_be_visible()
            expect(page.locator('#cc-raw')).to_have_text("202612320000")
            for i, (hours, when) in enumerate([(4, "Jan 1, 2027 at 00:00"), (7, "Jan 1, 2027 at 04:30"),
                                              (4, "Mar 1, 2027 at 00:00"), (4, "Feb 29, 2028 at 00:00")]):
                expect(dial).to_have_value('0')
                expect(page.locator('#cc-xml')).to_have_count(1)
                assert page.locator('#cc-xml').is_visible() == (i < 2)
                dial.press("End")
                expect(result).to_contain_text("Too far")
                dial.press("Home")
                page.locator('#cc-forward').click()
                page.locator('#cc-back').click()
                for _ in range(hours):
                    dial.press('ArrowRight')
                expect(result).to_contain_text('Correct! ' + when + ' UTC')
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, i)
                page.locator('#cc-next').click()
            page.locator('[data-case="1"]').click()
            expect(page.locator('#cc-raw')).to_have_text("202612320430")
        finally:
            page.close()
    page = browser.new_page(java_script_enabled=False, viewport={"width":320,"height":780})
    try:
        page.goto(url)
        page.locator('.cc-notes summary').click()
        expect(page.locator('.cc-notes')).to_contain_text("04:30 UTC")
        expect(page.locator('.cc-notes a[href$=".xml.txt"]')).to_have_count(2)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        page.close()
