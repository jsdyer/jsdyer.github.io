"""Exercise owner-only snapshots offline with invented counts and names."""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect
from traffic_browser import metrics_fixture


def examples():
    first, second = '2026-12-25', '2026-12-26'
    return [
        dict(id=first+'-shapbot', day=first, steps=[[5, 30], [8, 58]], redirects=55, missing=11,
             listedBand=90, outsideBand=0),
        dict(id=second+'-perplexitybot', day=second, listed=10, unlisted=10,
             first=[[10+i//10, i] for i in range(20)], edges=[[i+1] if i<19 else [] for i in range(594)]),
        dict(id=second+'-riverbot', day=second, waves=[[3, 6, 40], [35, 38, 59]], checks=12, low=11,
             high=88, regular=11, median=33),
        dict(id=second+'-planet-papers', day=second, start=20, series=[
            dict(family='GPTBot', minutes=[12]*8, rootBand=90, distinct=None),
            dict(family='OAI-SearchBot', minutes=[13]*8, rootBand=40, distinct=11)])
    ]


def check_patterns(browser, width=360, dist=None):
    site = 'https://coolcode.ca'
    collector = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
    root = dist or Path(__file__).resolve().parents[1] / 'dist'
    ctx = browser.new_context(viewport={'width': width, 'height': 850})
    requests, errors = [], []
    status = 200
    token = 'fictional-owner'
    through = int(datetime(2026, 12, 26, 6, tzinfo=timezone.utc).timestamp()*1000)
    signal = dict(kind='rhythm', family='Example', other=None, tool=None, volume=12,
                  metric=30, firstSeen=through-240000, lastSeen=through, active=True)
    row = dict(day='2026-12-26', through=through, captured=through+480000,
               sampled=True, closed=False, partial=True, signals=[signal])
    def serve(route):
        req = route.request
        u = urlsplit(req.url)
        if req.url.startswith(site+'/'):
            file = root / u.path.strip('/')
            if file.is_dir():
                file /= 'index.html'
            if file.is_file():
                return route.fulfill(path=file, **({'content_type':'text/javascript'} if file.suffix=='.mjs' else {}))
        headers = {'Access-Control-Allow-Origin':site, 'Access-Control-Allow-Headers':'Authorization'}
        if req.url.startswith(collector+'/admin/'):
            if req.method=='OPTIONS':
                return route.fulfill(status=204, headers=headers)
            if req.header_value('Authorization')!='Bearer '+token:
                return route.fulfill(status=403, headers=headers, json={})
            if u.path=='/admin/stats':
                return route.fulfill(json=metrics_fixture(req.url), headers=headers)
            if u.path=='/admin/reports':
                return route.fulfill(json={'reports':[]}, headers=headers)
            if u.path=='/admin/patterns':
                assert not req.header_value('Referer')
                query = parse_qs(u.query)
                requests.append(query)
                start, end = query['start'][0], query['end'][0]
                return route.fulfill(status=status, headers=headers, json=dict(
                    version=1, start=start, end=end, days=[row] if start<=row['day']<=end else [],
                    cases=[] if query.get('cases')==['0'] else examples()))
        if '/public/patterns' in req.url or 'patterns.json' in req.url:
            errors.append('Accessed public feed')
        return route.fulfill(status=404, headers=headers)
    try:
        ctx.route('**/*',serve)
        p = ctx.new_page()
        p.on('pageerror',lambda err: errors.append(str(err)))
        p.clock.install(time=datetime(2026,12,26,6,11,tzinfo=timezone.utc))
        p.goto(site+'/admin/#crawler-patterns')
        p.fill('#owner-token', token)
        assert not requests
        p.click('#unlock')
        block = p.locator('#cp-panel')
        expect(block).to_contain_text('12 distinct minutes')
        expect(p.locator('#cp-choices button')).to_have_count(4)
        chart = p.locator('#cp-chart')
        for index, label in enumerate(('New in each group','Long route','Per minute','Cumulative')):
            choice = p.locator('#cp-choices button').nth(index)
            choice.press('Enter')
            chart.get_by_role('button', name=label, exact=True).click()
            expect(choice).to_have_attribute('aria-pressed','true')
            assert block.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        p.locator('#cp-days button').first.click()
        expect(p.locator('#cp-matches')).to_contain_text('No capture')
        p.locator('#cp-days button').last.click()
        signal.update(active=False,lastSeen=through-240000)
        row['signals'].append(dict(signal,family='Second',firstSeen=through,lastSeen=through,active=True))
        p.clock.fast_forward(241000)
        expect(p.locator('#cp-matches')).to_contain_text('Earlier only')
        expect(p.locator('#cp-status')).to_contain_text('1 new match')
        assert requests[-1]['cases']==['0']
        expect(chart.get_by_role('button',name='Cumulative')).to_have_attribute('aria-pressed','true')
        p.select_option('#cp-name','Example')
        expect(p.locator('.cp-hit')).to_have_count(1)
        p.select_option('#cp-kind','boundary')
        expect(p.locator('#cp-matches')).to_contain_text('No matches')
        p.locator('#cp-panel > summary').click()
        before = len(requests)
        p.clock.fast_forward(241000)
        assert len(requests)==before
        status=403
        p.locator('#cp-panel > summary').click()
        expect(p.locator('#unlock')).to_be_visible()
        expect(block).to_have_count(0)
        assert not errors, errors
    finally:
        ctx.close()
