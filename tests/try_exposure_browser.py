"""Exercise the ISS camera, including keyboard, clipping, recall and the static view."""
from playwright.sync_api import expect


def check_exposure(browser, base):
    url = base.rstrip('/') + '/facts/try/exposure/'
    page = browser.new_page(viewport={"width": 320, "height": 760}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(url)
        expect(page.locator('#xp-info')).to_contain_text('26%')
        page.locator('[data-mm="300"]').press('Enter')
        page.locator('#xp-snap').press('Enter')
        expect(page.locator('#xp-info')).to_contain_text('Target reached · 92%')
        expect(page.locator('#xp-score')).to_have_text('1 of 6 lenses')
        page.locator('#xp-seconds').press('ArrowRight')
        page.locator('#xp-snap').click()
        expect(page.locator('#xp-info')).to_contain_text('Clipped')
        page.locator('#xp-offset').press('End')
        page.locator('#xp-seconds').press('Home')
        page.locator('#xp-snap').click()
        expect(page.locator('#xp-info')).to_contain_text('Out of frame')
        expect(page.locator('#xp-strip button')).to_have_count(4)
        page.locator('#xp-strip button').last.click()
        expect(page.locator('#xp-info')).to_contain_text('26%')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#xp-reset').click()
        expect(page.locator('#xp-film')).to_be_hidden()
        expect(page.locator('#xp-score')).to_have_text('0 of 6 lenses')
        assert not errors, errors
    finally:
        page.close()

    plain = browser.new_page(java_script_enabled=False)
    try:
        plain.goto(url)
        expect(plain.locator('#xp-info')).to_contain_text('26.0%')
        expect(plain.locator('#xp-controls')).to_be_hidden()
        expect(plain.locator('#xp-evidence')).to_be_visible()
    finally:
        plain.close()
