"""Check scoring, keyboard navigation, replay, source links and the no-script answer."""
from playwright.sync_api import expect


def check_confluence(browser, base):
    url = base + '/facts/try/confluence/'
    page = browser.new_page(viewport={'width': 320, 'height': 720}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    try:
        page.goto(url)
        cards = page.locator('.cf-card')
        active = page.locator('.cf-card:visible')
        total = cards.count()
        assert total >= 8
        expect(active.locator('.cf-result')).to_be_hidden()
        expect(active.locator('.cf-names')).to_contain_text('Yorkson Creek')
        expect(active.locator('.cf-tracks .cf-common')).to_be_visible()
        expect(active.locator('.cf-trace .cf-common')).to_be_hidden()
        for i in range(total):
            guess = active.get_attribute('data-join') if i > 0 else 'no'
            active.locator('button[value=' + guess + ']').press('Enter')
            expect(active.locator('h4')).to_be_focused()
            expect(page.locator('#cf-score')).to_have_text(f'{i} of {i+1} correct')
            if i == 0:
                expect(active.locator('h4')).to_contain_text('45.73 km')
                expect(active.locator('.cf-open')).to_have_attribute('href', '/watershedjourney/#area=bc&a=701648499&b=701653412')
            active.locator('summary').click()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            if i+1 < total:
                active.locator('.cf-next').click()
        page.locator('.cf-nav button').first.click()
        expect(active.locator('.cf-guess')).to_be_hidden()
        page.locator('#cf-reset').click()
        expect(active.locator('.cf-names')).not_to_contain_text('Yorkson Creek')
        expect(active.locator('.cf-result')).to_be_hidden()
        expect(page.locator('#cf-score')).to_have_text('')
        page.set_viewport_size({'width': 1240, 'height': 800})
        page.emulate_media(reduced_motion='no-preference')
        active.locator('button[value=yes]').click()
        active.locator('.cf-replay').click()
        assert active.locator('.cf-trace .cf-a').evaluate("p => getComputedStyle(p).animationName === 'cf-trace'")
        assert not errors, errors
    finally:
        page.close()
    plain = browser.new_page(java_script_enabled=False)
    try:
        plain.goto(url)
        expect(plain.locator('.cf-card:visible h4')).to_contain_text('45.73 km')
        expect(plain.locator('.cf-card:visible .cf-open')).to_be_visible()
    finally:
        plain.close()
