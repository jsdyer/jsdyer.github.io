"""Exercise the private Data Drawer with the owner fixture and no external requests."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect
from traffic_browser import ai_metrics_fixture, check_ai_panel, check_weekly_export, metrics_fixture


def history_fixture():
    day = '2026-05-12'
    totals = dict(measured=2, expected=2, files=7, code=54321, tests=2200, markup=200, styles=21,
                  source=51900, commits=10, bot=1, merges=0, tools=107, blank=101, comment=2, facts=14)
    return dict(schema=1, observed=day+'T06:26:00Z', totals=totals, languages={'Python': 54321},
                snapshots={day: totals}, catalogue={'2026-05-01': {'tools': 99}, '2026-05-10': {'tools': 108},
                                                    day: {'tools': 107}},
                calendar={'2026-05-01': dict(commits=8, bot=1, active=2, merges=0),
                          day: dict(commits=2, bot=0, active=1, merges=0)})


def check_drawer(browser):
    base = 'https://coolcode.ca'
    collector = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
    dist = Path(__file__).resolve().parents[1] / 'dist'
    context = browser.new_context(viewport={'width': 360, 'height': 800})
    token = 'local-test-only'
    periods, github, history, daily = [], [], [], []
    budget = []
    visits = []
    ai_state = None
    fail_owner = None

    def owner_day(d):
        return dict(opens=int(d >= 28), actions=int(d >= 28), estimated=d <= 28, uncovered=26 if d == 26 else 0)

    def repository(name, month, language):
        return dict(name=name, full_name='jsdyer/' + name, private=False, visibility='public',
                    stargazers_count=4, forks_count=1, language=language,
                    created_at=f'2026-{month}-01T08:00:00Z', pushed_at='2026-11-18T12:00:00Z')

    def serve(route):
        request = route.request
        url = urlsplit(request.url)
        if request.url.startswith(base + '/'):
            file = dist / url.path.strip('/')
            if file.is_dir():
                file /= 'index.html'
            if file.is_file():
                route.fulfill(path=file, **({'content_type': 'text/javascript'} if file.suffix == '.mjs' else {}))
                return
        headers = {'Access-Control-Allow-Origin': base, 'Access-Control-Allow-Headers': 'Authorization'}
        if request.url.startswith(collector + '/admin/'):
            if request.method == 'OPTIONS':
                route.fulfill(status=204, headers=headers)
            elif request.header_value('Authorization') != 'Bearer ' + token:
                route.fulfill(status=403, headers=headers, json={})
            elif url.path == '/admin/stats':
                query = parse_qs(url.query)
                periods.append(query['days'][0] if 'days' in query else query['hours'][0]+'h')
                if ai_state and set(query) == {'days'}:
                    assert request.method == 'GET' and not request.header_value('Referer')
                    stats = ai_metrics_fixture(request.url)
                    if ai_state == 'empty':
                        stats['aiSources'] = dict(first=None, partial=[], rows=[])
                    elif ai_state == 'unavailable':
                        stats['aiSources'] = None
                    return route.fulfill(json=stats, headers=headers)
                opens = query.get('traffic') == ['opens'] and query.get('days') != ['7']
                stats = metrics_fixture(request.url.replace('traffic=opens', 'traffic=clear') if opens else request.url)
                if opens:
                    stats['screening'].update(mode='opens', measured=3, flagged=2, reloads=0)
                if stats.get('days') == 7 and 'weeklyActionReach' not in stats:
                    breakdown = stats.get('screening',{}).get('mode') in ['automation','reloads']
                    stats.update(crawlerChecksBegan='2026-11-19T00:00:00Z',
                                 crawlerToolsBegan='2026-11-18T00:00:00Z',
                                 interactionsBegan='2026-11-18T00:00:00Z',
                                 toolEvidence=[
                                     dict(tool='nightfinder', recorded=3, screened=3, flagged=2, known=3,
                                          opens=1, reloads=0, interactions=1, activeDays=1, busiestDay=1),
                                     dict(tool='atip', recorded=1, screened=1, flagged=1, known=0,
                                          opens=0, reloads=0, interactions=0, activeDays=0)],
                                 crawlerTools=[
                                     dict(tool='nightfinder', family='OAI-SearchBot', views=1, days=1, status='match'),
                                     dict(tool='nightfinder', family='OAI-SearchBot', views=1, days=1, status='outside'),
                                     dict(tool='atip', family='Googlebot', views=1, days=1, status='unchecked')])
                    if breakdown:
                        stats['toolEvidence'] = [
                            dict(tool='nightfinder', recorded=9, screened=9, flagged=8, known=5,
                                 opens=0, reloads=1, interactions=0, activeDays=0, busiestDay=0)]
                        stats['crawlerTools'] = stats['crawlerTools'][:2]
                route.fulfill(json=stats, headers=headers)
            elif url.path == '/admin/tool-activity':
                days = int(parse_qs(url.query)['days'][0])
                end = date(2026, 11, 19)
                route.fulfill(headers=headers, json={
                    'from': (end - timedelta(days=days-1)).isoformat(), 'through': end.isoformat(),
                    'days': days, 'availableFrom': end.isoformat(), 'tools': [],
                    'questions': dict(began=end.isoformat(), rows=[
                        dict(tool='businessbench', target='businesssurvival', shown=8, followed=2)])
                })
            elif url.path == '/admin/growth-tools':
                query = parse_qs(url.query)
                days = int(query['days'][0])
                assert query['through'] == ['2026-12-29'] and days in (2, 4)
                series = []
                for d in range(30-days, 30):
                    def item(tool, kept, held, covered, actions):
                        return dict(tool=tool, opens=kept+held, kept=kept, held=held, actionOpens=covered,
                                    keptActions=actions if d >= 28 else None)
                    series.append(dict(day=f'2026-12-{d}', rule='revised', actionComplete=d >= 28, tools=[
                        item('nightfinder', d-12, d, d-12, 1),
                        item('observatoryatlas', d-25, 0, d-25, 1),
                        item('atip', 37-d, 0, 37-d, 0)]))
                packet = {'days': days, 'from': series[0]['day'], 'through': '2026-12-29', 'rows': series}
                if query.get('mine') == ['hide'] and fail_owner != 'tools':
                    packet['mine'] = dict(current=False, retro=True)
                    for day in series:
                        day['mine'] = owner_day(int(day['day'][-2:]))
                        for tool in day['tools']:
                            count = day['mine']['opens'] if tool['tool'] == 'observatoryatlas' else 0
                            tool['mine'] = dict(opens=count, actions=count)
                route.fulfill(headers=headers, json=packet)
            elif url.path in ('/admin/growth', '/admin/search-referrals'):
                daily.append(url.path)
                query = parse_qs(url.query)
                hiding = query.pop('mine', []) == ['hide']
                assert query == {'days': ['7']} and (not hiding or url.path == '/admin/growth')
                if hiding and fail_owner == 'growth':
                    route.fulfill(status=503, headers=headers, json={})
                    return
                rows = []
                for d in range(26, 31):
                    row = dict(day=f'2026-12-{d}', current=d == 30, partial=False)
                    if url.path == '/admin/growth':
                        row.update(rule='revised', opens=d*2, held=d, kept=d, actionIps=d-25,
                                   actionTools=d-25, actionOpens=d, actionSignals=d-25,
                                   keptActions=2 if d >= 28 else None, actionPartial=True)
                        if d == 30:
                            row.update(rule='distributed', distributed=21)
                        if hiding:
                            row['mine'] = owner_day(d)
                    else:
                        row.update(google=dict(total=10, opens=4, actions=1), bing=dict(total=2, opens=1, actions=1),
                                   duckduckgo=dict(total=6, opens=5, actions=0), googleOther=dict(total=0, opens=0, actions=0))
                    rows.append(row)
                route.fulfill(headers=headers, json={'days': 7, 'from': '2026-12-24', 'through': '2026-12-30',
                              'rows': rows, 'legacy': [dict(day='2026-12-26', google=5, duckduckgo=3, bing=3)],
                              **({'mine': dict(current=False, retro=True)} if hiding else {})})
            elif url.path == '/admin/visit-days':
                assert request.method == 'GET' and not request.header_value('Referer') and not url.query
                visits.append(request.url)
                sources = {name: dict(starts=0, seconds=0) for name in ('bing','duckduckgo','google','googleOther','other')}
                sources['bing'] = dict(starts=1, seconds=2)
                row = dict(day='2026-12-30', first=1, returning=3, limited=True, starts=1, seconds=2, sources=sources)
                route.fulfill(headers=headers, json=dict(today=row['day'], days=[row] if len(visits) != 2 else []))
            elif url.path == '/admin/d1-budget':
                assert request.method == 'GET' and not request.header_value('Referer') and not url.query
                budget.append(request.url)
                now = datetime(2026, 12, 30, 12, 15, tzinfo=timezone.utc)
                at = int(now.timestamp()*1000)
                row = dict(day='2026-12-30', checked=at, rowsRead=1250000, rowsWritten=92123,
                           lowAt=at, reserveAt=None, burstAt=at-300000, mode='low')
                if len(budget) == 2:
                    row.update(mode='reserve', rowsWritten=98000, reserveAt=at)
                if len(budget) == 3:
                    row.update(checked=at-36*60000, mode='normal', lowAt=None, rowsWritten=2000)
                route.fulfill(headers=headers, json=dict(today=row['day'], now=now.isoformat(),
                                                       days=[row] if len(budget) < 4 else []))
            elif url.path == '/admin/reports':
                route.fulfill(json={'reports': []}, headers=headers)
            else:
                route.fulfill(status=503, headers=headers)
        elif request.url == 'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/search-console.json?ref=main':
            if request.method == 'OPTIONS':
                route.fulfill(status=204, headers=headers)
                return
            assert request.header_value('Authorization') == 'Bearer ' + token
            assert not request.header_value('Referer')
            route.fulfill(headers=headers, json=dict(version=1, generated='2026-12-29T21:00:00Z',
                days=[dict(date='2026-12-27', site=[1, 153, 8.4], limited=[], tools=[], queries=[], pairs=[])]))
        elif request.url == 'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/drawer-history.json?ref=main':
            if request.method == 'OPTIONS':
                route.fulfill(status=204, headers=headers)
                return
            assert request.header_value('Authorization') == 'Bearer ' + token
            assert not request.header_value('Referer')
            history.append(request.url)
            route.fulfill(headers=headers, json=history_fixture())
        elif url.netloc == 'api.github.com' and url.path == '/users/jsdyer/repos':
            assert request.method == 'GET'
            assert not {'authorization', 'cookie', 'referer'}.intersection(request.all_headers())
            github.append(request.url)
            if len(github) == 1:
                route.fulfill(status=503, headers=headers, json={})
            else:
                route.fulfill(headers=headers, json=[
                    repository('jsdyer.github.io', '02', 'HTML'),
                    repository('nightfinder', '07', 'JavaScript'),
                    repository('outside-the-catalogue', '09', 'Rust'),
                ])
        else:
            route.fulfill(status=404, headers=headers)

    try:
        context.route('**/*', serve)
        page = context.new_page()
        page.goto(base + '/admin/#data-drawer')
        preview = page.locator('#dd-preview')
        expect(page.locator('#unlock')).to_be_enabled()
        expect(preview).to_have_count(0)
        assert not periods and not github
        page.fill('#owner-token', 'denied-test-user')
        page.click('#unlock')
        expect(page.locator('#sign-in-status')).to_contain_text('Access was denied')
        expect(preview).to_have_count(0)
        assert not periods and not github

        page.fill('#owner-token', token)
        page.click('#unlock')
        expect(page.locator('#data-drawer > details')).to_have_attribute('open', '')
        expect(preview).to_be_visible()
        expect(page.locator('#dd-chart')).to_be_visible()
        expect(page.locator('#dd-insight')).to_have_text(re.compile(r'\S'))
        first = page.locator('#dd-metrics > :first-child')
        expect(first).to_contain_text(re.compile(r'(?<!\d)10(?!\d)'))
        expect(page.locator('#dd-period')).to_have_value('7')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

        for key, order, total in [('opens', 'actionIps', 10), ('clear', 'clear', 1),
                                  ('automation', 'flagged', 8), ('reloads', 'reloads', 1)]:
            page.select_option('#dd-filter', key)
            expect(page.locator('[aria-label="Traffic filter"]')).to_have_value(key)
            expect(first).to_contain_text(str(total))
            evidence = page.locator('#dd-evidence')
            expect(evidence.get_by_label('Rank tools by')).to_have_value(order)
            if key == 'opens':
                expect(evidence).to_contain_text('Weekly IP estimates began')
                expect(evidence.locator('ol a').first).to_have_attribute('href', '/atip/')
                expect(evidence.locator('ol > li').first).to_contain_text('≈2')
                expect(evidence.locator('ol > li').last).to_contain_text('2 actions with IP coverage')
                with page.expect_download() as saved:
                    evidence.get_by_text('Tool totals CSV', exact=True).click()
                check_weekly_export(saved.value)
                for rank in ('actionSignals', 'viewIps', 'keptIps'):
                    evidence.get_by_label('Rank tools by').select_option(rank)
                    expected = '/atip/' if rank == 'keptIps' else '/nightfinder/'
                    expect(evidence.locator('ol a').first).to_have_attribute('href', expected)
                expect(evidence.locator('.dd-rank-hint')).to_contain_text('suspicious minutes')
                tip = evidence.get_by_role('tooltip')
                evidence.locator('.dd-burst-counts button').first.click()
                expect(tip).to_contain_text('Action IPs use the time of the action')
                page.keyboard.press('Escape')
                expect(tip).not_to_be_visible()
                evidence.locator('dt button').first.press('Enter')
                expect(tip).to_contain_text('Excludes detected automation')
                page.keyboard.press('Escape')
                picker = evidence.locator('.rank-choice').first
                expect(picker.locator('span')).to_have_text('Unique IPs outside suspicious bursts')
                expect(evidence.locator('.dd-burst-counts strong').first).to_have_text('≈2 IPs')
                assert picker.evaluate('box=>box.scrollWidth<=box.clientWidth && box.scrollHeight<=box.clientHeight')
                evidence.get_by_label('Rank tools by').select_option('activeMinutes')
                expect(evidence.locator('.dd-minute-counts strong').first).to_have_text('4 active min')
            if key == 'clear':
                expect(evidence.locator('ol > li').first.locator('dt').nth(1)).to_have_text('Unflagged views')
                expect(evidence.locator('ol > li').first.locator('dd').nth(1)).to_have_text('1')
                expect(evidence.locator('ol > li').last.locator('dd').nth(1)).to_have_text('0')
            if key == 'reloads':
                expect(evidence.locator('ol dt')).to_contain_text(['Refreshes'])
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.select_option('#dd-filter', 'all')
        expect(first).to_contain_text('10')
        page.click('#dd-compare-tools')
        comparison = page.locator('#dd-evidence')
        expect(comparison).to_be_focused()
        expect(comparison.get_by_label('Rank tools by')).to_have_value('recorded')
        expect(comparison.locator('.dd-evidence-summary')).to_contain_text('3 crawler claims · 1 of 2 checked loads matched (50%)')
        comparison.get_by_label('Rank tools by').select_option('claims')
        expect(page.locator('#dd-filter')).to_have_value('all')
        comparison.get_by_label('Crawler name').select_option('OAI-SearchBot')
        expect(comparison.locator('ol > li')).to_have_count(1)
        product = comparison.locator('ol > li')
        expect(product.get_by_role('link', name='Nightfinder', exact=True)).to_have_attribute('href', '/nightfinder/')
        sections = product.locator('details.tool-sections')
        sections.locator('summary').click()
        expect(sections.get_by_role('link', name='Observatory Atlas', exact=True)).to_have_attribute(
            'href', '/nightfinder/observatoryatlas/')
        crawler = product.locator('details').filter(has_text='OAI-SearchBot')
        crawler.locator('summary').click()
        expect(crawler.locator('ul')).to_contain_text('Outside list · 1 load on 1 UTC day')
        expect(sections.locator('ul')).to_be_visible()
        with page.expect_download() as saved:
            comparison.get_by_text('Crawler details CSV', exact=True).click()
        csv = saved.value.path().read_text()
        assert 'OAI-SearchBot' in csv and 'Googlebot' not in csv and token not in csv
        comparison.get_by_label('Find a tool').fill('no-matches-expected')
        expect(comparison.locator('.dd-evidence-summary')).to_contain_text('No tools match')
        comparison.get_by_label('Find a tool').fill('')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        slider = page.locator('#dd-slider')
        slider.press('Home')
        page.click('#dd-pin')
        change = page.locator('#dd-change')
        original = change.text_content()
        slider.press('End')
        expect(change).to_be_visible()
        expect(change).not_to_have_text(original)
        page.click('#dd-recent-actions')
        expect(page.locator('#dd-period')).to_have_value('48h')
        expect(comparison.get_by_label('Rank tools by')).to_have_value('actionIps')
        expect(comparison.locator('ol a').first).to_have_attribute('href', '/atip/')
        expect(comparison.locator('ol > li').first).to_contain_text('≈1')
        expect(comparison.locator('ol > li').last).to_contain_text('2 opens covered')
        with page.expect_download() as saved:
            comparison.get_by_text('Tool totals CSV', exact=True).click()
        csv = saved.value.path().read_text()
        assert 'Estimated unique IPs with a meaningful action' in csv and '"atip"' in csv.splitlines()[1]
        assert 'Until UTC (exclusive)' in csv and token not in csv
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.select_option('#dd-period', '24h')
        expect(comparison).to_contain_text('2026-11-18 13:15')
        comparison.get_by_label('Rank tools by').select_option('opens')
        expect(comparison.locator('ol a').first).to_have_attribute('href', '/nightfinder/')
        assert periods[-2:] == ['48h', '24h']
        page.select_option('#dd-period', '30')
        expect(slider).to_have_attribute('max', '29')
        assert '30' in periods and not github
        expect(comparison).to_have_count(0)

        page.click('[data-dd-group="github"]')
        expect(page.locator('#dd-status')).to_contain_text('503')
        assert len(github) == 1
        page.click('#dd-refresh')
        expect(first).to_contain_text(re.compile(r'(?<!\d)2(?!\d)'))
        assert len(github) == 2
        page.click('[data-dd-chart="languages"]')
        expect(preview).to_contain_text('JavaScript')
        expect(preview).not_to_contain_text('Rust')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('[data-dd-group="website"]')
        expect(first).to_contain_text(re.compile(r'(?<!\d)10(?!\d)'))

        assert not history
        page.click('[data-dd-group="history"]')
        expect(first).to_contain_text('54,321')
        page.click('.dd-milestones button')
        expect(page.locator('.dd-reading')).to_contain_text('2026-05-10')
        page.select_option('#dd-series', 'changes')
        expect(page.locator('.dd-reading')).to_contain_text('-1 net listings')
        assert page.locator('.dd-plot rect').last.evaluate('node => Number(node.getAttribute("height"))>0')
        page.click('[data-dd-chart="commits"]')
        page.select_option('#dd-series', 'unmarked')
        page.select_option('#dd-window', '7')
        expect(slider).to_have_attribute('max', '7')
        expect(page.locator('#dd-series')).to_have_value('unmarked')
        page.click('[data-dd-chart="reading-code"]')
        expect(slider).to_have_count(0)
        page.select_option('#dd-series', 'reading-facts')
        expect(page.locator('.dd-reading')).to_contain_text('14 facts')
        assert len(history) == 1
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert '54321' not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
        page.click('#dd-tool-activity')
        activity = page.locator('#dd-tool-activity-report')
        activity.get_by_role('button', name='Related questions').click()
        expect(activity.locator('.ta-summary dd')).to_have_text(['8', '2', '25%'])
        expect(activity.locator('ol li')).to_contain_text('Business Bench → Business Survival')
        expect(activity.locator('ol li')).to_contain_text('8 shown')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not daily
        page.click('#dd-growth')
        growth = page.locator('#dd-growth-report')
        expect(growth.locator('.gr-answer')).to_contain_text('53 → 57')
        expect(growth.locator('.gr-answer')).to_contain_text('2026-12-30 UTC · today so far')
        expect(growth.locator('.gr-totals dd')).to_have_text(['30', '≈5'])
        expect(growth.locator('.gr-checks dd')).to_have_text(['60', '−9', '−21', '30'])
        expect(growth.get_by_label('Hide my traffic')).not_to_be_checked()
        tools = growth.locator('.gt-panel')
        expect(tools.locator('.gt-summary')).to_contain_text('53 → 57 opens (+4)')
        expect(tools.locator('.gt-summary')).to_contain_text('First meaningful actions — → 4')
        tools.get_by_label('Find a tool or section').fill('Observatory Atlas')
        expect(tools.locator('.gt-list details')).to_have_count(1)
        tools.locator('.gt-list summary').click()
        expect(tools.locator('.gt-links')).to_contain_text('Observatory Atlas · 3 → 7 opens')
        expect(tools.locator('.gt-links a').last).to_have_attribute('href', '/nightfinder/observatoryatlas/')
        for width in (320, 390, 1280):
            page.set_viewport_size(dict(width=width, height=820))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size(dict(width=360, height=800))
        tools.get_by_role('button', name='Compare the last two days').click()
        expect(tools.locator('.gt-summary')).to_contain_text('First meaningful actions 2 → 2')
        tools.get_by_label('Rank by').select_option('loss')
        expect(tools.locator('.gt-list summary').first).to_contain_text('ATIP')
        growth.get_by_role('button', name='Action IPs').click()
        growth.get_by_role('slider').press('ArrowLeft')
        expect(growth.locator('.gr-readout')).to_contain_text('≈4 (partial)')
        expect(growth.locator('.gr-checks')).to_contain_text('Only the short burst check')
        expect(growth.locator('.gr-checks dd')).to_have_text(['58', '−29', '—', '29'])
        growth.get_by_role('slider').press('ArrowRight')
        expect(growth.locator('.gr-readout')).to_contain_text('today so far')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('#dd-search-referrals')
        referrals = page.locator('#dd-search-referrals-report')
        expect(referrals.locator('.gr-answer')).to_contain_text('4 opens · 1 Web click')
        expect(referrals.locator('.gr-readout')).to_contain_text('Pending')
        engagement = referrals.locator('.gr-engagement')
        expect(engagement).to_contain_text('4 complete Pacific days')
        expect(engagement.locator('dt')).to_have_text(['Google 25%', 'DuckDuckGo 0%', 'Bing 100%'])
        expect(engagement).to_contain_text('4 actions · 16 opens')
        expect(engagement).to_contain_text('one action changes the rate by 25 percentage points')
        referrals.locator('.gr-switch select').select_option('duckduckgo')
        expect(referrals.locator('.gr-readout')).to_contain_text('DuckDuckGo opens 5')
        expect(referrals.locator('.gr-readout')).not_to_contain_text('Web clicks')
        assert not visits
        visit = referrals.locator('.gr-visits')
        visit.locator('summary').first.click()
        expect(visit.locator('.gt-summary')).to_contain_text('Today · Limited')
        expect(visit.locator('.gt-summary')).to_contain_text('3 returning · 1 first seen')
        expect(visit.locator('dl div').filter(has_text='Bing')).to_contain_text('1 start · 2 second tools')
        expect(visit).not_to_contain_text('%')
        visit.get_by_text('Daily figures · tool visits').click()
        for width in (320, 390, 1280):
            page.set_viewport_size(dict(width=width, height=820))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert engagement.evaluate('el => el.scrollWidth <= el.clientWidth')
            assert visit.evaluate('el => el.scrollWidth <= el.clientWidth')
        visit.get_by_role('button', name='Refresh visits').click()
        expect(visit).to_contain_text('No visits recorded yet')
        expect(visit.locator('dl')).to_have_count(0)
        page.evaluate("location.hash='#growth'")
        expect(page.locator('#growth-report .gr-answer')).to_contain_text('53 → 57')
        expect(page.locator('#growth-report .gt-summary')).to_contain_text('53 → 57 opens (+4)')
        page.evaluate("location.hash='#search-referrals'")
        expect(page.locator('#search-referrals-report .gr-answer')).to_contain_text('4 opens · 1 Web click')
        expect(page.locator('#search-referrals-report .gr-engagement dt')).to_have_text(
            ['Google 25%', 'DuckDuckGo 0%', 'Bing 100%'])
        assert len(visits) == 2
        admin_visits = page.locator('#search-referrals-report .gr-visits')
        admin_visits.locator('summary').first.click()
        expect(admin_visits.locator('.gt-summary')).to_contain_text('3 returning · 1 first seen')
        assert len(visits) == 3
        assert daily == ['/admin/growth', '/admin/search-referrals'] * 2
        assert not budget
        page.evaluate("location.hash='#dd-budget'")
        drawer_budget = page.locator('#dd-budget-report')
        expect(drawer_budget.locator('.d1-state')).to_contain_text('Low usage')
        expect(drawer_budget).to_contain_text('7,877 left')
        expect(drawer_budget).to_contain_text('Surge recorded at 12:10 UTC')
        expect(drawer_budget.get_by_role('meter', name='Rows read against daily D1 limit')).to_have_attribute('max', '5000000')
        expect(page.locator('#dd-results')).to_be_hidden()
        expect(page.locator('#dd-filter')).to_be_hidden()
        drawer_budget.locator('summary').click()
        expect(drawer_budget.locator('li')).to_contain_text('Low usage 12:15')
        page.evaluate("location.hash='#cloudflare'")
        admin_budget = page.locator('#cloudflare-budget')
        expect(admin_budget.locator('.d1-state')).to_contain_text('Low usage')
        assert len(budget) == 1
        for width in (320, 390, 1280):
            page.set_viewport_size(dict(width=width, height=844))
            for report in (drawer_budget, admin_budget):
                assert report.evaluate('el => el.scrollWidth <= el.clientWidth && el.clientWidth > 0')
        admin_budget.get_by_role('button', name='Refresh safeguard').click()
        expect(drawer_budget.locator('.d1-state')).to_contain_text('Reserve')
        expect(admin_budget).to_contain_text('2,000 left')
        drawer_budget.get_by_role('button', name='Refresh safeguard').click()
        expect(admin_budget.locator('.d1-state')).to_contain_text('D1 reading overdue')
        admin_budget.get_by_role('button', name='Refresh safeguard').click()
        expect(drawer_budget.locator('.d1-state')).to_contain_text('No current D1 reading')
        expect(drawer_budget.get_by_role('meter')).to_have_count(0)
        assert len(budget) == 4
        page.evaluate("location.hash='#dd-growth'")
        expect(drawer_budget).to_be_hidden()
        growth.get_by_label('Hide my traffic').check()
        expect(growth.locator('.gr-switch')).to_be_visible()
        expect(growth.locator('.gr-answer')).to_contain_text('Action IPs and tools used include your traffic')
        expect(growth.locator('.gr-readout')).to_contain_text('Action IPs ≈5')
        expect(growth.locator('.gr-checks dd')).to_have_text(['60', '−9', '−21', '−1', '29'])
        growth.get_by_role('button', name='Opens', exact=True).click()
        expect(growth.locator('.gr-answer')).to_contain_text('Partial check · 53 → 55')
        expect(growth.locator('.gr-answer')).to_contain_text('Before hiding my traffic 53 → 57 · Hidden 0 → 2')
        expect(growth.locator('.gr-answer')).not_to_contain_text('%')
        growth.get_by_role('slider').press('ArrowLeft')
        expect(growth.locator('.gr-readout')).to_contain_text('2026-12-29 UTC')
        expect(growth.locator('.gr-readout')).to_contain_text('Shown opens 28')
        expect(growth.locator('.gr-readout')).to_contain_text('Eligible opens 58')
        expect(tools.locator('.gt-summary')).to_contain_text('Estimate · 27 → 28 opens')
        expect(tools.locator('.gt-summary')).to_contain_text('First meaningful actions 1 → 1')
        tools.get_by_role('combobox', name='Show').select_option('hidden')
        expect(tools.locator('.gt-list details')).to_have_count(1)
        tools.locator('.gt-list summary').click()
        expect(tools.locator('.gt-links')).to_contain_text('Observatory Atlas · 2 → 3 opens')
        assert page.evaluate("localStorage.getItem('coolcode:admin:growth:hide')") == '1'
        for width in (320, 390, 1280):
            page.set_viewport_size(dict(width=width, height=820))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.evaluate("location.hash='#growth'")
        admin = page.locator('#growth-report')
        expect(admin.get_by_label('Hide my traffic')).to_be_checked()
        expect(admin.locator('.gr-answer')).to_contain_text('53 → 55')
        expect(admin.locator('.gt-summary')).to_contain_text('Partial check · 53 → 55 opens')
        expect(admin.locator('.gt-summary')).to_contain_text('Actions before hiding my traffic — → 4 · Hidden — → 2')
        fail_owner = 'tools'
        admin.get_by_role('button', name='Compare', exact=True).click()
        expect(admin.locator('.gt-panel')).to_contain_text('Owner check unavailable')
        expect(admin.locator('.gt-summary')).to_have_count(0)
        fail_owner = 'growth'
        admin.get_by_role('button', name='Refresh', exact=True).click()
        expect(admin).to_contain_text('Owner check unavailable')
        expect(admin.locator('.gr-answer')).to_have_count(0)
        fail_owner = None
        admin.get_by_label('Hide my traffic').uncheck()
        expect(admin.locator('.gr-answer')).to_contain_text('53 → 57')
        expect(admin.locator('.gt-summary')).to_contain_text('53 → 57 opens (+4)')
        expect(growth.get_by_label('Hide my traffic')).not_to_be_checked()
        assert page.evaluate("localStorage.getItem('coolcode:admin:growth:hide')") is None
        admin.get_by_role('link', name='Inspect distributed cases').click()
        expect(page.locator('#cp-panel')).to_have_attribute('open', '')
        assert page.url.endswith('#crawler-patterns')
        page.click('#sign-out')
        expect(page.locator('#gate')).to_be_visible()
        expect(page.locator('#dashboard')).to_be_empty()
        expect(preview).to_have_count(0)
        assert token not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
        assert len(github) == 2

        # Open the AI drawer directly before unlocking. Use a separate fixture
        # with both days of tagged traffic and a checked date with no matches.
        ai_state = 'ready'
        page.goto(base + '/admin/#dd-ai-referrals')
        page.fill('#owner-token', token)
        page.click('#unlock')
        expect(page.locator('#dd-ai-referrals')).to_have_attribute('aria-pressed', 'true')
        drawer = page.locator('#dd-ai-referrals-report')
        expect(drawer.locator('.ai-head')).to_be_visible()
        before = periods.copy()
        check_ai_panel(page, drawer)
        assert periods == before
        expect(page.locator('#dd-filter')).to_be_hidden()
        period = page.get_by_label('AI referrals date range')
        expect(period.locator('option[value$="h"]')).to_have_count(0)
        period.select_option('30')
        expect(drawer.locator('.ai-note')).to_contain_text('3 of 30 UTC dates')
        expect(drawer.get_by_label('AI service')).to_have_value('chatgpt')
        expect(drawer.get_by_label('AI traffic')).to_have_value('all')
        assert periods[-1] == '30'
        ai_state = 'empty'
        period.select_option('90')
        expect(drawer).to_contain_text('No AI measurement')
        expect(drawer.locator('table')).to_have_count(0)
        ai_state = 'ready'
        page.click('[data-dd-group="website"]')
        expect(drawer).to_have_count(0)
        page.evaluate("location.hash='#referrers'")
        report = page.locator('#ai-referrals-report')
        sources = page.locator('.referral-report')
        expect(sources).to_contain_text('10 of 10 pageviews covered')
        expect(sources).to_contain_text('4 measured with an unknown source')
        saved_sources = sources.inner_text()
        before = periods.copy()
        check_ai_panel(page, report)
        assert saved_sources == sources.inner_text() and periods == before
        page.get_by_label('Referrer period').select_option('1')
        expect(report.locator('.ai-note')).to_contain_text('1 of 1 UTC dates')
        expect(report.get_by_label('AI service')).to_have_value('chatgpt')
        expect(report.get_by_label('AI traffic')).to_have_value('all')
        expect(report.locator('tbody tr')).to_have_count(1)
        expect(sources).to_contain_text('6 of 6 pageviews covered')
        ai_state = 'unavailable'
        page.get_by_role('button', name='Refresh referrers', exact=True).click()
        expect(report).to_contain_text('AI referral data is unavailable')
        expect(report.locator('table')).to_have_count(0)
        expect(sources).to_contain_text('6 of 6 pageviews covered')
        page.click('#sign-out')
        expect(page.locator('#dashboard')).to_be_empty()
        assert 'aiSources' not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
    finally:
        context.close()
