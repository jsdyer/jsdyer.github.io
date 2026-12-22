"""Exercise article activities and a comparison with missing readings."""
from playwright.sync_api import expect


def check_tail(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 850}, has_touch=True)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.url

    def story(slug):
        page.goto(base + '/field-notes/' + slug + '/')
        expect(page.locator('.try-note output')).to_be_visible()
        fits()

    try:
        page.goto(base+'/field-notes/')
        search = page.locator('#note-finder input[type=search]')
        expect(search).to_be_visible()
        total = page.locator('article.entry').count()
        expect(page.locator('article.entry:visible')).to_have_count(total)
        search.fill('Shubenacadie')
        page.reload()
        expect(search).to_have_value('Shubenacadie')
        expect(page.locator('article.entry:visible')).to_have_count(1)
        search.fill('No such story 99999')
        expect(page.locator('[data-spin]')).to_be_disabled()
        page.click('[data-clear]')
        page.check('#note-finder [type=checkbox]')
        count = page.locator('article.entry:visible').count()
        assert 0 < count < total
        expect(page.locator('article.entry:visible .note-sheet')).to_have_count(count)
        page.click('[data-spin]')
        expect(page.locator('article.entry h2 a:focus')).to_have_count(1)
        fits()

        story('comparing-egg-carton-prices')
        number = page.locator('.try-note input').nth(2)
        number.fill('30')
        expect(page.locator('.try-note output')).to_contain_text('$11.55')
        number.fill('')
        expect(page.locator('.try-note output')).to_contain_text('whole eggs')
        page.click('.try-note button')
        expect(number).to_have_value('18')

        story('london-stamp-packet-2')
        expect(page.locator('.try-note output')).to_contain_text('455')
        expect(page.locator('.try-note')).to_contain_text('470 advertised varieties')
        page.select_option('.try-note select','1')
        expect(page.locator('.try-note output')).to_contain_text('15 qualifying orders')
        expect(page.locator('.try-note')).to_contain_text('295 advertised varieties')

        story('plaskett-plate-dates')
        expect(page.locator('.tn-date div')).to_have_count(3)
        assert 'plate=6953' in page.get_attribute('.try-note a','href')
        page.select_option('.try-note select','0')
        expect(page.locator('.try-note a')).to_be_hidden()

        story('shubenacadie-sam-six-weeks-of-weather')
        page.select_option('.try-note select','3')
        expect(page.locator('.tn-count .tn-gap')).to_have_count(7)
        expect(page.locator('.try-note output')).to_contain_text('35 of 35')

        page.goto(base+'/connections/price-drop/')
        answer = page.locator('#comparison-answer')
        expect(answer).to_contain_text('$49.00')
        expect(page.locator('#drop-sums')).to_contain_text('$27.50')
        page.get_by_role('button', name='Across the border', exact=True).click()
        expect(answer).to_contain_text('extra $7.00')
        page.locator('#drop-recovered').fill('17,00')
        expect(answer).to_contain_text('$10.00 ahead')
        page.locator('#drop-postage').fill('')
        expect(page.locator('#drop-output')).to_be_hidden()
        expect(answer).to_contain_text('return cost')
        fits()

        page.goto(base+'/connections/company-costs/')
        page.locator('#landing .choices button').first.click()
        page.locator('#drone .choices button').nth(1).click()
        expect(page.locator('#score')).to_contain_text('2 of ')
        fits()
        page.get_by_role('button',name='Retry missed (1)').click()
        expect(page.locator('#score')).to_contain_text('1 of ')
        expect(page.locator('#landing .right')).to_have_count(0)
        expect(page.locator('#drone .right')).to_have_count(1)
        page.locator('#landing .choices button').nth(1).click()
        expect(page.locator('#score')).to_contain_text('2 correct')
        page.locator('.quiz-progress button').last.click()
        expect(page.locator('#score')).to_be_hidden()

        storm = {'label':'Example', 'start':'2022-09-23T00:00:00Z', 'end':'2022-09-23T03:00:00Z',
                 'stations':[{'code':'00491', 'differences':[.1,.3,-.8,.35]+[None]*4+[-.9,-.3,-.8,-.7]}]}
        page.route('**/stormtracks/data/harbours.json', lambda r: r.fulfill(
            json={'retrieved':'2026-12-05','storms':{'test':storm}}))
        page.goto(base+'/connections/harbour-storms/')
        focus = page.locator('#storm-focus')
        expect(focus).to_contain_text('+0.350')
        expect(page.locator('#storm-hour')).to_have_attribute('max','2')
        page.tap('#storm-next')
        expect(focus).to_contain_text('no reading')
        expect(page.locator('#storm-sample')).to_be_hidden()
        page.tap('#storm-next')
        expect(focus).to_contain_text('-0.300')
        page.tap('#storm-best')
        page.locator('summary',has_text='Add historical').click()
        page.fill('#counts',storm['start']+',0')
        page.click('#apply-counts')
        expect(focus).to_contain_text('0 crossings supplied')
        fits()
        page.set_viewport_size({"width":1280,"height":850})
        page.press('#storm-hour','End')
        expect(focus).to_contain_text('-0.300')
        fits()

        page.goto(base+'/topics/holiday-workshop/')
        expect(page.locator('#pick option')).to_have_count(30)
        for value in page.locator('#pick option').evaluate_all('opts=>opts.map(o=>o.value)'):
            page.select_option('#pick',value)
            path = page.get_attribute('#more','href')
            assert path and path != '/holidayclock/', value
        assert not errors, errors
    finally:
        page.close()
