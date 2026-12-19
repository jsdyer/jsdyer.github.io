"""The short homepage experiments work directly and through the lazy picker."""
from playwright.sync_api import expect


def check_fresh_visuals(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def choose(name):
        page.locator('.fresh-visuals a[href="/' + name + '/"]').click()
        panel = page.locator('#dd-' + name + ':not([data-pending-panel])')
        expect(panel).to_be_visible()
        expect(page.locator("#visual-choice")).to_have_value(name)
        expect(page.locator('.fresh-visuals [aria-current]')).to_have_attribute("href", "/" + name + "/")
        assert panel.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    try:
        page.goto(base + '/')
        expect(page.locator('#data-desk[data-route-ready]')).to_be_visible()
        choose('perspective')
        page.click('#fp-double')
        expect(page.locator('#fp-ratio')).to_have_text('0.5×')
        page.click('#fp-match')
        expect(page.locator('#fp-near')).to_have_value('150')
        expect(page.locator('#fp-ratio')).to_have_text('1×')
        assert page.locator('#fp-link').get_attribute('href').endswith('#scene=coast&far=150&near=1.5')
        page.uncheck('#fp-show')
        expect(page.locator('#fp-guides')).to_have_css('display', 'none')
        page.click('#fp-reset')
        expect(page.locator('#fp-near')).to_have_value('75')

        choose('fixorreplace')
        expect(page.locator('#fr-result')).to_have_text('Replacing costs $40 less.')
        page.press('#fr-life', 'ArrowRight')
        expect(page.locator('#fr-result')).to_have_text('Repairing costs $50 less.')
        page.fill('#fr-quote', '450')
        expect(page.locator('#fr-result')).to_have_text('Both cost $900.')
        page.fill('#fr-power', '90')
        expect(page.locator('#fr-result')).to_have_text('Replacing costs $300 less.')
        page.click('#fr-reset')
        expect(page.locator('#fr-even')).to_have_text('$360')

        choose('crossingclock')
        expect(page.locator('#ccr-port option')).to_have_count(26)
        expect(page.locator('#ccr-month option')).to_have_count(79)
        expect(page.locator('#ccr-percent')).to_have_text('86.83%')
        expect(page.locator('#ccr-change')).to_have_text('Up 1.08 percentage points')
        expect(page.locator('#ccr-strip button:disabled')).to_have_count(2)
        page.select_option('#ccr-port', 'pacific-highway')
        page.click('#ccr-strip button[value="2025-10"]')
        expect(page.locator('#ccr-percent')).to_have_text('97.04%')
        assert page.locator('#ccr-link').get_attribute('href').endswith('?view=standards&port=pacific-highway&month=2025-10')
        page.select_option('#ccr-month', '2019-04')
        expect(page.locator('#ccr-prior')).to_contain_text('outside the archive')
        expect(page.locator('#ccr-strip button:disabled')).to_have_count(3)
        page.go_back()
        expect(page.locator('#dd-fixorreplace')).to_be_visible()
        assert not errors, errors
    finally:
        page.close()
    static = browser.new_page(java_script_enabled=False)
    try:
        for slug, reading in [('perspective', '1×'), ('fixorreplace', '$40 less'), ('crossingclock', '86.83%')]:
            static.goto(base + '/' + slug + '/')
            panel = static.locator('#dd-' + slug)
            expect(panel).to_be_visible()
            expect(panel).to_contain_text(reading)
            assert not panel.locator(':is(button,input,select):enabled').count()
    finally:
        static.close()
