"""Try both sides of the 30-foot boundary and complete the sample tray."""
from playwright.sync_api import expect


def check_drill(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 760}, reduced_motion='reduce')
    try:
        page.goto(base + '/facts/try/drill/')
        depth = page.locator('#dr-depth')
        collect = page.locator('#dr-collect')
        depth.fill('29')
        collect.click()
        expect(page.locator('#dr-message')).to_contain_text('Go deeper')
        depth.press('ArrowRight')
        expect(page.locator('#dr-now .dr-hit')).to_have_count(2)
        assert 'left=BC-123889&right=NS-170608&units=ft&depth=30#depth-probe' in page.locator('#dr-check').get_attribute('href')
        for i, n in enumerate([30, 83, 41, 70, 10, 21]):
            if i:
                collect.click()
            depth.fill(str(n))
            collect.click()
            expect(page.locator('#dr-count')).to_have_text(f'{i+1} of 6 collected')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#dr-slots button').first.click()
        expect(depth).to_have_value('30')
        page.locator('#dr-reset').click()
        expect(depth).to_have_value('0')
        expect(page.locator('#dr-count')).to_have_text('0 of 6 collected')
        page.locator('.dr-paper summary').click()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    finally:
        page.close()
