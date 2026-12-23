"""The short homepage experiments work directly and through the lazy picker."""
from playwright.sync_api import expect


def check_fresh_visuals(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def choose(name):
        page.select_option('#visual-choice', name)
        panel = page.locator('#dd-' + name + ':not([data-pending-panel])')
        expect(panel).to_be_visible()
        expect(page.locator("#visual-choice")).to_have_value(name)
        expect(page.locator('#dd-tab-' + name)).to_have_attribute('aria-selected','true')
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
        for slug, reading in [('perspective', '1×'), ('fixorreplace', '$40 less'), ('crossingclock', '86.83%'),
                              ('archiveweight', '30.6%')]:
            static.goto(base + '/' + slug + '/')
            panel = static.locator('#dd-' + slug)
            expect(panel).to_be_visible()
            expect(panel).to_contain_text(reading)
            assert not panel.locator(':is(button,input,select):enabled').count()
    finally:
        static.close()


def check_new_explorers(browser, base):
    page = browser.new_page(viewport={"width":320, "height":850})
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))

    def open_experiment(slug):
        page.select_option('#visual-choice', slug)
        panel = page.locator('#dd-' + slug + ':not([data-pending-panel])')
        expect(panel).to_be_visible()
        expect(page.locator('#dd-tab-' + slug)).to_have_attribute('aria-selected','true')
        assert panel.evaluate('node=>node.scrollWidth <= node.clientWidth + 1')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    try:
        page.goto(base + '/')
        open_experiment('archiveweight')
        expect(page.locator('#aw-reference')).to_have_text('8,852')
        expect(page.locator('#aw-selected')).to_have_text('32')
        page.press('#dd-archiveweight [data-measure=bytes]', 'Enter')
        expect(page.locator('#aw-selected')).to_have_text('1,166,646,951 B')
        expect(page.locator('#aw-summary')).to_contain_text('30.6% more')
        page.click('#dd-archiveweight [data-measure=mean]')
        expect(page.locator('#aw-selected')).to_have_text('36,457,717 B')
        expect(page.locator('#aw-summary')).to_contain_text('361.2 times')
        page.select_option('#aw-format', 'pdf')
        expect(page.locator('#aw-selected')).to_have_text('1,519,945 B')
        page.click('#dd-archiveweight [data-measure=count]')
        expect(page.locator('#aw-selected')).to_have_text('4,030')
        expect(page.locator('#dd-archiveweight .dd-proof-links a').first).to_have_attribute(
            'href', 'https://coolcode.ca/webhistory/?view=formats#vancouver')

        open_experiment('phoneline')
        expect(page.locator('#du-percent')).to_have_text('75%')
        page.select_option('#du-speed','28800')
        expect(page.locator('#du-percent')).to_have_text('100%')
        expect(page.locator('#du-total')).to_contain_text('6m 40s')
        assert page.locator('#du-link').get_attribute('href').endswith('#kb=1440&bps=28800')

        open_experiment('ricebowls')
        expect(page.locator('#rb-sum')).to_have_text('$18.50')
        expect(page.locator('#rb-used')).to_have_text('$9.95')
        page.click('#rb-more')
        expect(page.locator('#rb-sum')).to_have_text('$22.68')
        expect(page.locator('#rb-dishes use')).to_have_count(6)
        page.check('#rb-stock')
        expect(page.locator('#rb-sum')).to_have_text('$18.50')
        page.press('#rb-servings', 'Home')
        expect(page.locator('#rb-veg')).to_have_text('$0.00')

        open_experiment('gatewalk')
        page.click('#gw-delay')
        expect(page.locator('#gw-at')).to_have_text('09:35')
        page.press('#gw-wait','End')
        expect(page.locator('#gw-result')).to_contain_text('35 min past')
        page.uncheck('#gw-check')
        expect(page.locator('#gw-at')).to_have_text('09:55')
        page.click('#gw-reset')
        expect(page.locator('#gw-at')).to_have_text('09:20')

        open_experiment('renderlab')
        expect(page.locator('#rl-result')).to_contain_text('25% more')
        page.click('#rl-tie')
        expect(page.locator('#rl-b')).to_have_text('16 Wh')
        page.press('#rl-watts','Home')
        expect(page.locator('#rl-result')).to_contain_text('50% less')
        page.go_back()
        expect(page.locator('#dd-gatewalk')).to_be_visible()
        assert not errors, errors
    finally:
        page.close()


def check_all_visuals(browser, base):
    """The picker can leave every visited panel mounted in the same document."""
    page = browser.new_page(viewport={"width": 320, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(base + '/shopfronts/')
        ids = page.locator('#visual-choice option').evaluate_all('options => options.map(o => o.value)')
        assert len(set(ids)) == page.locator('[data-desk-tab]').count()
        for slug in ids:
            page.select_option('#visual-choice', slug)
            panel = page.locator('#dd-' + slug + ':not([data-pending-panel])')
            expect(panel).to_be_visible()
            expect(panel.locator('[data-retry-visual]')).to_have_count(0)
            assert panel.evaluate('el => el.scrollWidth <= el.clientWidth + 1'), slug
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), slug
            unnamed = panel.locator('input[type=range]').evaluate_all("""inputs => inputs
                .filter(e => !e.labels.length && !e.hasAttribute('aria-label') && !e.hasAttribute('aria-labelledby'))
                .map(e => e.id)""")
            assert not unnamed, (slug, unnamed)
        duplicates = page.locator('#data-desk [id]').evaluate_all("""nodes => nodes
            .filter(n => document.getElementById(n.id) !== n).map(n => n.id)""")
        assert not duplicates, duplicates
        assert not errors, errors
    finally:
        page.close()
