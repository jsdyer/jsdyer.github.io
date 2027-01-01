"""End-to-end checks using only the bundled examples, including keyboard and print."""
from urllib.parse import urljoin
from playwright.sync_api import expect
from try_eclipse_browser import check_eclipse
from try_midnight_browser import check_midnight
from try_exposure_browser import check_exposure
from try_postmark_browser import check_postmark
from try_confluence_browser import check_confluence
from try_spring_browser import check_spring
from try_drill_browser import check_drill
from try_camping_browser import check_camping


def check_curiosity(browser, base):
    start = base + "/facts/try/"
    page = browser.new_page(viewport={"width": 320, "height": 760}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url

    try:
        page.goto(start)
        fits()
        assert page.locator('.cab-card img').evaluate_all('images => images.length >= 14 && images.every(i => i.naturalWidth)')
        keys = ("midnight", "eclipse", "exchanges", "broadband", "sunlight", "names", "votes", "lake",
                "camping", "drill", "postmark", "exposure", "confluence", "spring")
        for key in keys:
            assert page.locator(f'.cab-card[href="/facts/try/{key}/"]').count() == 1
        for i, size in enumerate((5, 4, 5), start=1):
            page.locator('[data-picks]').nth(i).click()
            expect(page.locator('.cab-card:visible')).to_have_count(size)
            fits()
        pool = page.locator('.cab-card:visible').evaluate_all('cards => cards.map(c=>c.href)')
        page.click('#cab-shuffle')
        page.wait_for_url(lambda url: url in pool)
        page.goto(start + "broadband/")
        fits()
        page.locator("#bb-slider").press("Home")
        assert page.locator(".bb-lights .lit").count() == 0
        for i, share in enumerate((80, 88, 92)):
            if i:
                page.click("#bb-next")
            page.click("#bb-check")
            assert page.locator(".bb-lights .lit").count() == share
            expect(page.locator("#bb-verdict")).to_contain_text(str(share))
            fits()
        page.click("#bb-reset")
        expect(page.locator("#bb-slider")).to_be_visible()
        page.goto(start + "votes/")
        assert page.locator('#vote-riding option').count() == 343
        page.click('#vote-tie')
        expect(page.locator('#vote-status')).to_contain_text('tie')
        page.click('#vote-flip')
        link = page.get_attribute('#vote-share', 'href')
        assert 'moved=3' in link
        page.goto(urljoin(page.url, link))
        expect(page.locator('#vote-status')).to_contain_text('leads by 2')
        assert '35118' in page.get_attribute('#vote-record', 'href')
        fits()
        page.goto(start + "sunlight/")
        page.select_option('#sun-a', 'calgary')
        page.locator('[data-sun-month="11"]').press("Enter")
        assert 'month=12' in page.get_attribute('#sun-link', 'href')
        assert 'calgary' in page.get_attribute('#sun-share', 'href')
        page.click('#sun-play')
        expect(page.locator('#sun-play')).to_have_text('Stop')
        page.click('#sun-play')
        fits()
        page.goto(start + "lake/")
        page.click('#lake-reveal')
        expect(page.locator('#lake-result')).to_contain_text('11.6')
        page.select_option('#lake-metric', 'oxygen')
        page.locator('#lake-depth').press('End')
        link = page.get_attribute('#lake-record', 'href')
        assert 'depth=11.5' in link and 'metric=oxygen' in link
        fits()
        page.click('#lake-reset')
        expect(page.locator('#lake-guess')).to_be_visible()
        page.goto(start + "names/")
        page.locator('#nw-year').press('Home')
        page.click('#nw-peak')
        expect(page.locator('#nw-year')).to_have_value('1975')
        page.locator('#nw-examples button').filter(has_text='Jeffrey').click()
        expect(page.locator('#nw-year')).to_have_value('1981')
        assert 'jeffrey' in page.get_attribute('#nw-record', 'href').lower()
        page.select_option('#nw-area', 'nova-scotia')
        page.click('#nw-form button')
        expect(page.locator('#nw-coverage')).to_contain_text('11 of 106 annual lists')
        expect(page.locator('#nw-coverage')).to_contain_text('93 in 1985')
        expect(page.locator('#nw-national')).to_be_visible()
        page.locator('#nw-year').press('End')
        page.click('#nw-prev')
        expect(page.locator('#nw-number')).to_have_text('93 registrations in 1985')
        expect(page.locator('#nw-next')).to_be_disabled()
        page.locator('#nw-year').press('ArrowRight')
        expect(page.locator('#nw-number')).to_have_text('No top 20 listing in 1986')
        expect(page.locator('.nw-selected.nw-gap')).to_have_css('background-color', 'rgba(0, 0, 0, 0)')
        page.click('#nw-prev')
        page.click('#nw-prev')
        page.click('#nw-next')
        expect(page.locator('#nw-year')).to_have_value('1985')
        fits()
        page.emulate_media(media='print')
        expect(page.locator('#nw-printout')).to_be_visible()
        expect(page.locator('#nw-coverage')).to_be_visible()
        expect(page.locator('#nw-key')).to_contain_text('higher than zero')
        expect(page.locator('#nw-prev')).to_be_hidden()
        expect(page.locator('.cab-next')).to_be_hidden()
        assert not errors, errors
    finally:
        page.close()

    plain = browser.new_page(java_script_enabled=False)
    try:
        for key, selector in [('lake', '#lk-evidence'), ('votes', '#vote-record'),
                              ('sunlight', '#sun-link'), ('names', '#nw-record')]:
            plain.goto(start + key + '/')
            expect(plain.locator(selector)).to_be_visible()
            assert plain.locator('.cab-next .cab-card').count() == 3
            assert plain.locator('.cab-next .cab-all').is_visible()
    finally:
        plain.close()

    check_midnight(browser, base)
    check_eclipse(browser, base)
    check_exposure(browser, base)
    check_postmark(browser, base)
    check_confluence(browser, base)
    check_spring(browser, base)
    check_drill(browser, base)
    check_camping(browser, base)
