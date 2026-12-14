"""Check the two parks, a real tie, full score, share link and suppressed groups."""
from playwright.sync_api import expect


def check_camping(browser, base):
    start = base + '/facts/try/camping/'
    page = browser.new_page(viewport={'width':320,'height':740},reduced_motion='reduce')
    errors = []
    page.on("pageerror",lambda exc:errors.append(str(exc)))
    try:
        page.goto(start)
        expect(page.locator('#cmp-title')).to_contain_text('Labour Day 2024')
        page.locator('[data-park="1"]').press("Enter")
        expect(page.locator('#cmp-verdict')).to_contain_text('Right! Caribou Munroes by 95 days')
        expect(page.locator('#cmp-bars a').first).to_contain_text('52 days')
        assert 'park=Rissers+Beach' in page.locator('#cmp-bars a').first.get_attribute('href')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click('#cmp-custom summary')
        page.select_option('#cmp-a','Amherst Shore')
        page.select_option('#cmp-b','Mira River')
        page.click('#cmp-set')
        page.click('#cmp-tie')
        expect(page.locator('#cmp-verdict')).to_contain_text('Right! A tie at 17 days')
        saved = page.url
        for i in range(4):
            page.click('#cmp-next')
            page.click('[data-park="0"]')
            expect(page.locator('#cmp-score')).to_contain_text('of '+str(i+2))
        expect(page.locator('#cmp-next')).to_contain_text('Play again')
        page.click('#cmp-next')
        expect(page.locator('#cmp-score')).to_contain_text('Five rounds')
        page.goto(saved)
        expect(page.locator('[data-park="0"]')).to_contain_text('Amherst Shore')
        page.click('#cmp-custom summary')
        page.select_option('#cmp-date','2011-08-01')
        page.select_option('#cmp-kit','Tent')
        page.click('#cmp-set')
        expect(page.locator('#cmp-title')).to_contain_text('Natal Day 2011')
        expect(page.locator('#cmp-when')).to_contain_text('Tents')
        page.goto(start+'#week=constructor&a=bad&b=names')
        expect(page.locator('[data-park="0"]')).to_contain_text('Rissers Beach')
        assert not errors,errors
    finally:
        page.close()
