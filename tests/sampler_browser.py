"""Test a visitor task in each new homepage panel, using the real picker."""
from urllib.parse import urlsplit

from playwright.sync_api import expect


def check_sampler(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 850}, has_touch=True)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + '/topics/canadian-data-quiz/')
        questions = [('soldfor', 0, '$329'), ('screencredits', 1, 'Epitome'),
                     ('plateflip', 2, '10.8 times'), ('daybudget', 1, 'three hours')]
        for tool, choice, text in questions:
            active = page.locator('#game .round:visible')
            expect(active).to_have_attribute('data-tool', tool)
            expect(active.locator('.reveal')).not_to_be_visible()
            active.locator('button').nth(choice).press('Enter')
            expect(active.locator('.reveal')).to_contain_text(text)
            assert active.locator('.explore').get_attribute('href').startswith('/' + tool + '/#')
            assert active.locator('small a').get_attribute('href').startswith('https://')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.tap('#advance')
        expect(page.locator('#result h2')).to_contain_text('4 out of 4')
        expect(page.locator('#result li')).to_have_count(4)
        page.tap('#advance')
        expect(page.locator('#tally')).to_have_text('0 correct')
        page.locator('#game .round:visible button').last.tap()
        expect(page.locator('#game .miss')).to_have_count(1)
        expect(page.locator('#tally')).to_have_text('0 correct')
        page.tap('#choose-set')
        page.tap('[data-set="2"]')
        assert page.url.endswith('#set=2')
        expect(page.locator('#progress')).to_have_text('Question 1 of 4')
        # The next-set button rotates through the remaining games and returns
        # to the first set with its previous guess still visible.
        for number, rounds in [
            (2, [('junkdrawer', 1, '67%'), ('dialback', 0, '23.1%'),
                 ('parkencounters', 1, '386 staff hours'), ('cashortap', 2, '$141')]),
            (3, [('householdrewind', 1, '54.5%'), ('tapechange', 0, 'January 1980'),
                 ('adreceipt', 2, '$71.44'), ('lastpayphone', 1, '1,250')]),
            (4, [('aircheckdiary', 2, '12 minutes 55 seconds'), ('parkingledger', 1, '157,398'),
                 ('rainbarrel', 0, '13 to 23'), ('libraryperks', 2, 'Yukon')]),
            (5, [('sameflight', 2, '22 decisions'), ('channelbooks', 0, '$144,822,704'),
                 ('stayregister', 1, '2,551'), ('droughtclock', 1, '23 consecutive months')]),
            (6, [('drifttracks', 0, '1.2 km'), ('testedshelf', 1, '17 samples'),
                 ('brandtrail', 2, 'Videotron'), ('arrivalclock', 1, '1,595')]),
            (7, [('whalegrid', 2, 'four announced'), ('streetworkdiary', 1, '624 claims'),
                 ('crownlosses', 0, '7,830,198'), ('evreceipts', 2, '568 lease requests')]),
            (8, [('firstonline', 2, '46.4%'), ('mintmarks', 0, '16,942,000 toonies'),
                 ('starlisten', 1, '50.6 years'), ('tenancyclock', 1, '171.7 days')]),
            (9, [('applianceplate', 0, '44 kWh'), ('campcalendar', 2, '235 reservations'),
                 ('signalrelics', 0, '1982'), ('hauntatlas', 1, '1984')]),
            (10, [('petnamewaves', 0, '84th'), ('fireorigin', 1, '1,876'),
                  ('browserwars', 2, 'IE 10'), ('wordtimeline', 1, '23.44')]),
            (11, [('streetnamesakes', 1, 'Tansley'), ('cameracabinet', 0, 'Sun 660'),
                  ('elevatordiary', 2, '70 elevator-days'), ('measuredhere', 1, '3.8225')]),
            (12, [('stampshelf', 2, '550 varieties'), ('cancon-atlas', 1, '1,028'),
                  ('federalcompetitions', 0, '21,730'), ('planetpapers', 1, '56%')]),
            (13, [('eclipseatlas', 2, '2044 and 2099'), ('paperchequetrail', 0, '$89.4 million'),
                  ('pantryprices', 2, '81 months'), ('charttimemachine', 1, '17 years')]),
            (14, [('parkvisits', 1, '24,249'), ('ballparkdiary', 0, '4–2 in 1992'),
                  ('cityglow', 1, '46.46'), ('foodlabledger', 2, '28 of 85')]),
            (15, [('ferrycountss', 0, '61 to Halifax'), ('fraudpulse', 1, '12,848'),
                  ('publicartatlas', 0, '2 map pins'), ('sparecycles', 2, '10.19 turns')]),
            (16, [('shipwrecks', 2, '54 records each'), ('priceatlas', 1, '5¢ ahead'),
                  ('otherworldnames', 1, '301 times'), ('namewaves', 1, '1,326 registrations')]),
            (17, [('retrocomputerstore', 0, '$1 more'), ('fireballledger', 2, '1,185 metres'),
                  ('bookgraveyard', 0, '210 words'), ('postmarkplaces', 1, '984 days')]),
            (18, [('lakeprofiles', 0, '3,350 brook trout'), ('citycheques', 2, '$69,507'),
                  ('clamground', 1, '2,090 cases'), ('crossingcam', 2, '2,159')]),
            (19, [('bikecounts', 0, '18 starts'), ('maplegarage', 1, 'optional extra'),
                  ('schoolhouseledger', 2, '$640'), ('expensereceipt', 0, '$33')]),
        ]:
            assert page.url.endswith('#set=' + str(number))
            for tool, choice, text in rounds:
                active = page.locator('#game .round:visible')
                expect(active).to_have_attribute('data-tool', tool)
                expect(active.locator('.reveal')).not_to_be_visible()
                assert active.locator('button').evaluate_all(
                    "(answers) => answers.every(b => b.scrollWidth <= b.clientWidth + 1)")
                active.locator('button').nth(choice).tap()
                expect(active.locator('.reveal')).to_contain_text(text)
                marker = '?' if tool in {'aircheckdiary', 'parkingledger', 'drifttracks', 'streetworkdiary', 'mintmarks', 'campcalendar'} else '#'
                route = {'cameracabinet': '/photolab/cameracabinet/',
                         'mintmarks': '/collectorcatalogue/mintmarks/',
                         'retrocomputerstore': '/decadebox/retrocomputerstore/',
                         'wordtimeline': '/headlinevault/wordtimeline/',
                         'brandtrail': '/mergerdiary/brandtrail/',
                         'junkdrawer': '/householdrewind/junkdrawer/',
                         'dialback': '/atlanticdial/dialback/',
                         'parkencounters': '/parkvisits/parkencounters/',
                         'stampshelf': '/collectorcatalogue/stampshelf/',
                         'applianceplate': '/tariffbench/applianceplate/',
                         'lastpayphone': '/telecompulse/lastpayphone/',
                         'starlisten': '/skygeometry/starlisten/',
                         'pinballyears': '/arcadechronicle/pinballyears/',
                         'firstonline': '/householdrewind/firstonline/',
                         'cordcutbench': '/subscriptionaudit/cordcutbench/',
                         'browserwars': '/webhistory/browserwars/',
                         'libraryperks': '/libraryworkbench/libraryperks/',
                         'yesterdaysgroceries': '/priceatlas/yesterdaysgroceries/',
                         'priceatlas': '/priceatlas/cart-flip/',
                         'sparecycles': '/sciencearcade/sparecycles/',
                         'tapechange': '/formatshift/tapechange/'}.get(tool, '/' + tool + '/')
                href = active.locator('.explore').get_attribute('href')
                assert href.startswith(route + marker), (tool, href, route + marker)
                assert active.locator('.scene use').get_attribute('href') == '#scene-' + tool
                assert page.locator('#scene-' + tool).count() == 1
                assert active.locator('small a').get_attribute('href').startswith('https://')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.tap('#advance')
            expect(page.locator('#result h2')).to_contain_text('4 out of 4')
            expect(page.locator('#result li')).to_have_count(4)
            page.tap('#other-set')
        assert '#' not in page.url
        expect(page.locator('#game .round:visible .miss')).to_have_count(1)
        expect(page.locator('#advance')).to_be_visible()
        page.tap('#choose-set')
        page.tap('[data-set="2"]')
        expect(page.locator('#result h2')).to_contain_text('4 out of 4')
        page.reload()
        expect(page.locator('#game .round:visible')).to_have_attribute('data-tool', 'junkdrawer')
        expect(page.locator('#tally')).to_have_text('0 correct')
        expect(page.locator('#game .round:visible .reveal')).not_to_be_visible()
        page.goto(base + '/buoytrail/')
        expect(page.locator('.fresh-visuals a')).to_have_count(4)
        expect(page.locator('#bt-path')).to_have_text('3792.4 km')
        page.click('#bt-turn')
        expect(page.locator('#bt-caption')).to_contain_text('closer')
        page.select_option('#bt-track', '0012246')
        page.click('#bt-turn')
        expect(page.locator('#bt-caption')).to_contain_text('52.1 km closer')
        page.press('#bt-step', 'Home')
        expect(page.locator('#bt-away')).to_have_text('0.0 km')
        assert '?buoy=0012246&at=' in page.get_attribute('#bt-link', 'href')
        page.click('#bt-play')
        expect(page.locator('#bt-play')).to_have_text('Pause')

        def show(slug, shortcut=False):
            if shortcut:
                page.locator(f'.fresh-visuals a[href="/{slug}/"]').click()
                expect(page.locator('.fresh-visuals [aria-current]')).to_have_attribute('href', '/'+slug+'/')
            else:
                page.select_option('#visual-choice',slug)
            expect(page.locator('#dd-'+slug+' .xp')).to_be_visible()
            expect(page.locator('#visual-choice')).to_have_value(slug)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), slug

        page.locator('.fresh-visuals a[href="/buried/"]').click()
        expect(page.locator('#br-chart')).to_contain_text('$759,171,310')
        for i, (slug, result) in enumerate([
            ('channelbooks', '$149,937,007'), ('citycheques', '$336,460'),
            ('testedshelf', 'No action listed'), ('crownlosses', '$1,892,090'),
            ('crownlosses', '$386,112,000'),
            ('soldfor', '$500'), ('screencredits', 'Prairie Pants'),
            ('evreceipts', '168'), ('plateflip', '1.32 kg'), ('ix-ledger', '$47,205,336'),
            ('householdrewind', '33.4%'), ('crossingcam', '2,166'),
            ('arrivalclock', '112,030'), ('fireorigin', '94')
        ]):
            page.locator('#br-files button').nth(i).click()
            if i == 4:
                expect(page.locator('#br-chart')).to_contain_text('417')
                assert '$' not in page.locator('#br-chart').inner_text()
                assert '#tab=claims&year=2026&by=rows' in page.get_attribute('#br-open', 'href')
            page.locator('#br-toggle button').nth(1).click()
            expect(page.locator('#br-chart')).to_contain_text(result)
            if slug in {'screencredits', 'evreceipts', 'plateflip', 'householdrewind', 'crossingcam', 'arrivalclock', 'fireorigin'}:
                assert '$' not in page.locator('#br-chart').inner_text()
            suffix = '?books=2026#nonprofits' if slug == 'ix-ledger' else '#'
            assert page.get_attribute('#br-open', 'href').startswith(f'https://coolcode.ca/{slug}/'+suffix)
            assert page.get_attribute('#br-source', 'href').startswith('https://')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        for i, (target, result) in enumerate([
            ('expensereceipt/?city=', '$220'),
            ('fraudpulse/?view=counterfeit', '8,494'),
            ('foodlabledger/authenticity/?food=olive-oil', '28'),
            ('priceatlas/northern-food-basket/?a=iqaluit', '$741'),
            ('priceatlas/yesterdaysgroceries/#budget=1913', '$14.024'),
            ('charityflows/nonprofits/?corp=3574946', '$44,556,600'),
            ('obsiledger/?view=internal&bank=td&year=2024', '1,009'),
            ('householdrewind/junkdrawer/#device=phones&action=depot', '64%'),
            ('daybudget/#age=8&activity=5', '210 min'),
            ('atlanticdial/dialback/#audience=teens&year=2007&format=contemporary', '27.3%'),
            ('telecompulse/lastpayphone/#year=2025&mode=revenue', '$96.91'),
            ('parkvisits/parkencounters/#year=2024', '2,654 h'),
            ('adreceipt/#year=2023-2024', '$8,553,474.73'),
            ('formatshift/tapechange/#month=1979-11&mode=ship', '1,129,025'),
            ('cashortap/#year=2025&mode=value', '9.6%'),
            ('aircheckdiary/across-the-dial/', '102'),
            ('backgrounddose/?round=TDS2019', '502.8727 Bq/kg'),
            ('paperchequetrail/?trayYear=2024-2025', '588,977'),
            ('crownlosses/#tab=debt', '$10,857,812,010'),
            ('sameflight/?quarter=2026-06', '6.2'),
            ('rainbarrel/?surveyYear=2023', '14%'),
            ('cinematrail/box-office/', '$14.04'),
            ('tripbrief/?report=2025-2026', '1,322'),
            ('whichbin/?kg=10', '8.05%'),
            ('householdrewind/tapes-vs-games/', '26%'),
            ('parkingledger/?street=RICHARDS', '16,447'),
            ('streetworkdiary/?payoutMonth=2013-04', '$188,478.01'),
            ('libraryworkbench/edmonton-holds/', '172'),
            ('beachsheet/?shore=Queensland', '16,579')
        ], 14):
            page.select_option('#br-choice', str(i))
            page.locator('#br-toggle button').nth(1).click()
            expect(page.locator('#br-chart')).to_contain_text(result)
            expect(page.locator('#br-files button').nth(i)).to_have_attribute('aria-pressed', 'true')
            assert page.get_attribute('#br-open', 'href').startswith('https://coolcode.ca/' + target)
            assert page.get_attribute('#br-source', 'href').startswith('https://')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        show('lastinning', True)
        page.tap('#li-next')
        expect(page.locator('#li-status')).to_contain_text('Toronto wins 8–6')
        expect(page.locator('#li-next')).to_be_disabled()
        page.select_option('#li-game','ATL199210240')
        expect(page.locator('#li-before')).to_be_disabled()
        assert page.locator('.li-park thead th').count() == 12
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        show('instantfilm', True)
        page.tap('#if-toggle')
        expect(page.locator('#if-result')).to_contain_text('Both fit')
        page.press('#if-pos','End')
        expect(page.locator('#if-result')).not_to_contain_text('Both fit')
        show('tapedeck')
        page.click('#td-play')
        expect(page.locator('#td-msg')).to_contain_text('No picture')
        page.click('#td-match')
        expect(page.locator('#td-msg')).to_contain_text('Playing')
        assert 'player=hi8' in page.get_attribute('#td-link','href')
        show('icebalance')
        page.click('#ib-missing')
        expect(page.locator('#ib-bars')).to_contain_text('No annual value')
        page.click('#ib-find')
        expect(page.locator('#ib-answer')).to_contain_text('Both gained')
        show('starlines')
        expect(page.locator('#sl-marks g')).to_have_count(19)
        page.click('#sl-fit')
        assert 'period=14.39625' in page.get_attribute('#sl-link','href')
        page.select_option('#sl-line','5')
        assert 'line=h' in page.get_attribute('#sl-link','href')
        show('chargecurve')
        page.fill('#cv-r','8.5')
        expect(page.locator('#cv-result')).to_contain_text('On target')
        page.click('#cv-run')
        page.click('#cv-reset')
        expect(page.locator('#cv-result')).to_contain_text('2.303')
        page.emulate_media(reduced_motion='reduce')
        page.click('#cv-run')
        expect(page.locator('#cv-live')).to_have_text('4.97 V')
        page.click('#cv-run')
        expect(page.locator('#cv-live')).to_have_text('0.00 V')
        page.emulate_media(reduced_motion='no-preference')
        show('sortlunch')
        expect(page.locator('#sb-count')).to_have_text('1 of 6 · 0 right')
        for colour in ('blue','green','grey','blue','green','grey'):
            page.tap(f'#sb-bins button[value="{colour}"]')
            expect(page.locator('#sb-msg')).to_contain_text('Correct')
            if colour == 'grey' and page.locator('#sb-next').inner_text() == 'Play again':
                expect(page.locator('#sb-count')).to_have_text('6 of 6 right')
            page.click('#sb-next')
        show('fastclock')
        page.click('#fc-second')
        expect(page.locator('#fc-elapsed')).to_have_text('12 days')
        page.fill('#fc-rate','-1')
        page.click('#fc-year')
        expect(page.locator('#fc-delta')).to_contain_text('31.536 s behind')
        page.click('#fc-sync')
        expect(page.locator('#fc-second')).to_be_disabled()
        show('wordgrid')
        cells = page.locator('#wg-board button')
        for _ in range(3):
            page.click('#wg-hint')
            index = cells.evaluate_all('bs=>bs.findIndex(b=>b.getAttribute("aria-pressed")==="true")')
            letters = cells.all_text_contents()
            word = page.locator('#wg-targets li:not(.wg-done)').first.evaluate(
                r"n=>n.textContent.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toUpperCase()")
            for dx, dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1)]:
                x, y = index%8+dx*(len(word)-1), index//8+dy*(len(word)-1)
                if 0<=x<8 and 0<=y<8 and ''.join(letters[index+i*(dx+8*dy)] for i in range(len(word))) == word:
                    cells.nth(8*y+x).press('Enter')
                    break
            else:
                raise AssertionError(word)
        expect(page.locator('#wg-tip')).to_contain_text('all three')
        page.click('#wg-new')
        expect(page.locator('#wg-targets .wg-done')).to_have_count(0)
        page.set_viewport_size({"width": 1440, "height": 920})
        for slug in ('buoytrail','lastinning','instantfilm','tapedeck','starlines','icebalance',
                     'chargecurve','sortlunch','fastclock','wordgrid'):
            show(slug)
        # A cold top-bar visit should show the choices before any rotating fact.
        page.set_viewport_size({"width": 320, "height": 568})
        # The shared finder runs only at the production origin. Fulfil its
        # requests from the test server so this check stays offline.
        def local_quiz(route):
            path = urlsplit(route.request.url).path
            if path == "/topics/canadian-data-quiz/" or path.startswith(("/assets/", "/field-notes/")):
                return route.fulfill(response=route.fetch(url=base + path))
            route.abort()

        page.route("**/*", local_quiz)
        page.goto("https://coolcode.ca/topics/canadian-data-quiz/#set=14")
        expect(page.locator('#game .round:visible')).to_have_attribute('data-tool', 'parkvisits')
        expect(page.locator('cc-finder')).to_be_visible()
        choices = page.locator('#game .round:visible .choices')
        expect(choices.locator('button')).to_have_count(3)
        assert choices.evaluate("e => e.getBoundingClientRect().bottom <= innerHeight")
        assert page.evaluate("document.querySelector('cc-finder').getBoundingClientRect().top >= 0")
        assert page.evaluate("document.querySelector('#quiz-facts').getBoundingClientRect().top >= document.querySelector('#game').getBoundingClientRect().bottom")
        assert not errors, errors
    finally:
        page.close()
