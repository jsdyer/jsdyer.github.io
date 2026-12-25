"""Private HTTP archive tests. Serve the built dashboard locally and intercept all traffic."""
from datetime import datetime, timezone
import base64
import gzip
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect
from traffic_browser import metrics_fixture


def snapshot(day, limited=False):
    tool = 'planetpapers'
    fields = dict(requests=6200, bytes=12345678, hits=None if limited else 35, crawlers=5400)
    result = dict(day=day, **{'from': day+'T07:00:00Z'}, until=day+'T08:00:00Z', sampled=limited,
                partial=True, limited=limited, **fields, missing=5500, large=22,
                tools=[dict(tool=tool, **fields, missing=5500)],
                hours=[dict(hour='07', **fields, missing=5500, large=22)],
                files=[dict(missing=0, path='/planetpapers/data/papers.columns.json.gz', watched=True, requests=22,
                            bytes=560000, hits=None if limited else 4, crawlers=11,
                            gets=None if limited else 17, heads=None if limited else 5,
                            partialGets=None if limited else 3)],
                bots=[dict(family='ShapBot', requests=5400, missing=5400, large=11, bytes=910000,
                           tools=[dict(tool=tool, requests=5400, missing=5400)])],
                errors=[dict(kind='page', requests=5500, crawlers=5400)],
                statuses=[dict(status=404, requests=5500), dict(status=200, requests=700)],
                countries=[] if limited else [dict(country='CA', requests=6200, bytes=12345678)],
                cache=[] if limited else [dict(status='hit', requests=35), dict(status='miss', requests=6165)])

    if not limited:
        window = {'from': day+'T07:30:00Z', 'until': day+'T08:00:00Z', 'sampled': True}
        result['sweepState'] = dict(day=day, until=int(datetime.fromisoformat(window['until'].replace('Z','+00:00')).timestamp()*1000),
            sampled=True, partial=True, active=[], pending=None, best=[
              dict(family='ShapBot', tool=tool, requests=230, distinct=185, minutes=6, ordered=False),
              dict(family='SampleBot', tool='flightweather', requests=150, distinct=120, minutes=3, ordered=True,
                   evidence=dict(start=430,errors=0,limited=None,bins=[
                       dict(requests=50,distinct=40,positions=list(range(i,i+40))) for i in (1,61,201)]))])
        result['verification'] = dict(**window, requests=3000,
            categories=[dict(category='Unclassified', requests=2900), dict(category='Search Engine Crawler', requests=100)],
            byAgent=[dict(family='ShapBot', category='Unclassified', requests=2900),
                     dict(family='TestCrawler', category='Search Engine Crawler', requests=100)])
        result['firewall'] = dict(**window, events=4, kinds=[dict(kind='Browser Integrity Check', events=4)],
            networks=[dict(asn=64500, events=4)], referrers=[dict(domain='Internal', events=4)],
            agents=[dict(family='TestCrawler', events=4)], statuses=[dict(status=403, events=4)],
            tools=[dict(tool='planetpapers', events=4)])
        result['responses'] = dict(**window, events=14, kinds=[dict(kind='server', events=14)],
            agents=[dict(family='ShapBot', events=14)], statuses=[dict(status=504, events=14)],
            tools=[dict(tool='planetpapers', events=14)])
        result['bots'].append(dict(family='CoolCode checks',requests=80,missing=0,large=0,bytes=310000,
                                   tools=[dict(tool='atip',requests=45,missing=0)]))
        result['crawlers']+=80
        result['checksFrom']=window['from']
        result['checks']=[dict(job='Render checks',requests=60,bytes=225000,hits=4),
                          dict(job='Catalogue dates',requests=14,bytes=75000,hits=0)]
        result['files'].append(dict(missing=0, path='/carecompass/data/latest.json',watched=True,
          requests=4,bytes=640000,hits=2,crawlers=0,gets=4,heads=0,partialGets=0))
        result['browser']=dict(**window,tools=[
            dict(tool='carecompass',views=8,sources=[dict(source='Google',count=6),dict(source='Internal',count=2)],
                samples=11,lcpMs=1751,inpMs=75),
            dict(tool='atip',views=3,sources=[dict(source='ChatGPT',count=3)],samples=2,lcpMs=460,inpMs=None)])
    return result


def check_edge(browser, width=360, dist=None):
    base = 'https://coolcode.ca'
    collector = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
    dist = dist or Path(__file__).resolve().parents[1] / 'dist'
    context = browser.new_context(viewport={'width': width, 'height': 810})
    logs, errors = [], []
    token = 'local-test-only'

    def serve(route):
        request = route.request
        url = urlsplit(request.url)
        if request.url==base+'/radarscope/data/directory.json':
            assert not request.header_value('Authorization')
            return route.fulfill(json=dict(asOf='2026-12-27',total=1,removed=[],entries=[
                dict(name='ShapBot',operator='Parallel',category='SEARCH_ENGINE_CRAWLER',patternCount=1,
                     first='2026-12-25', changed='2026-12-27')]))
        if request.url.startswith(base+'/'):
            file = dist / url.path.strip('/')
            if file.is_dir():
                file /= 'index.html'
            if file.is_file():
                return route.fulfill(path=file, **({'content_type': 'text/javascript'} if file.suffix == '.mjs' else {}))
        headers = {'Access-Control-Allow-Origin': base, 'Access-Control-Allow-Headers': 'Authorization'}
        if request.url.startswith(collector+'/admin/'):
            if request.method == 'OPTIONS':
                return route.fulfill(status=204, headers=headers)
            if request.header_value('Authorization') != 'Bearer '+token:
                return route.fulfill(status=403, headers=headers, json={})
            if url.path == '/admin/stats':
                metrics=metrics_fixture(request.url)
                if 'traffic=opens' in request.url:
                    metrics.update({'from':'2026-12-25','through':'2026-12-27',
                       'interactions':[dict(tool='atip',views=1)],
                       'screening':dict(mode='opens',measured=12,recorded=15,included=10,reloads=1,flagged=1)})
                return route.fulfill(json=metrics, headers=headers)
            if url.path == '/admin/reports':
                return route.fulfill(json={'reports': []}, headers=headers)
            if url.path == '/admin/edge':
                assert not request.header_value('Referer')
                args = parse_qs(url.query)
                start, end = args['start'][0], args['end'][0]
                logs.append((start, end))
                days = [snapshot(d, d == '2026-12-25') for d in ['2026-12-25', '2026-12-27'] if start <= d <= end]
                packed = [base64.b64encode(gzip.compress(json.dumps(d).encode())).decode() for d in days]
                return route.fulfill(json=dict(start=start, end=end, first='2026-12-25', packed=packed), headers=headers)
        return route.fulfill(status=404, headers=headers)

    try:
        context.route('**/*', serve)
        page = context.new_page()
        page.clock.set_fixed_time(datetime(2026, 12, 27, 9, tzinfo=timezone.utc))
        page.on('pageerror', lambda err: errors.append(str(err)))
        page.goto(base+'/admin/#edge-requests')
        expect(page.locator('#unlock')).to_be_enabled()
        assert not logs
        page.fill('#owner-token', token)
        page.click('#unlock')
        expect(page.locator('#edge-results')).to_be_visible()
        assert logs == [('2026-12-25', '2026-12-27')]
        expect(page.locator('#edge-status')).to_contain_text('1 missing day')
        expect(page.locator('#edge-totals')).to_contain_text('N/A')
        expect(page.locator('#edge-plot button:disabled')).to_have_count(1)
        expect(page.locator('#edge-evidence')).to_contain_text('100 of 3,000')
        expect(page.locator('#edge-evidence')).to_contain_text('4 events recorded')
        page.locator('#edge-evidence button').first.click()
        expect(page.locator('#edge-table')).to_contain_text('TestCrawler · Search Engine Crawler')
        page.fill('#edge-find', 'shapbot')
        expect(page.locator('#edge-table')).to_contain_text('ShapBot · Unclassified')
        expect(page.locator('#edge-summary')).to_contain_text('2,900 requests')
        expect(page.locator('#edge-summary')).to_contain_text('0 with a verified category (0%)')
        page.select_option('#edge-group', 'categories')
        expect(page.locator('#edge-find')).to_have_value('')
        page.click('#edge-choices [data-key="responses"]')
        expect(page.locator('#edge-table')).to_contain_text('5xx · server error')
        expect(page.locator('#edge-table')).to_contain_text('Error responses')
        page.click('#edge-choices [data-key="firewall"]')
        for group, text in [('kinds', 'Browser Integrity Check'), ('networks', 'AS64500'),
                            ('referrers', 'Internal'), ('agents', 'TestCrawler'), ('statuses', '403')]:
            page.select_option('#edge-group', group)
            expect(page.locator('#edge-table')).to_contain_text(text)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), group
        page.select_option('#edge-day', '2026-12-25')
        expect(page.locator('#edge-summary')).to_contain_text('No capture')
        expect(page.locator('#edge-group')).to_be_disabled()
        page.click('#edge-reset')
        expect(page.locator('#edge-group')).to_be_enabled()
        page.click('#edge-choices [data-key="sweeps"]')
        expect(page.locator('#edge-summary')).to_contain_text('1 of 3 UTC days checked')
        expect(page.locator('#edge-table')).to_contain_text('185')
        expect(page.locator('#edge-table')).to_contain_text('Minute detail unavailable')
        page.fill('#edge-find','ShapBot planet')
        expect(page.locator('#edge-table tbody tr')).to_have_count(1)
        page.fill('#edge-find','directory order 07:10')
        expect(page.locator('#edge-table tbody tr')).to_have_count(1)
        page.locator('#edge-table summary').click()
        expect(page.locator('#edge-table details')).to_contain_text('5xx server errors 0')
        expect(page.locator('#edge-table details')).to_contain_text('429 rate limits unavailable')
        expect(page.locator('#edge-table ol li')).to_have_count(3)
        expect(page.locator('#edge-table ol li').nth(1)).to_contain_text('07:11 UTC · 50 requests · at least 40 records · directory positions 61–100')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.fill('#edge-find','unseen bot')
        expect(page.locator('#edge-summary')).to_contain_text('No matching runs')
        page.fill('#edge-find','')
        page.select_option('#edge-day','2026-12-25')
        expect(page.locator('#edge-find')).to_be_disabled()
        expect(page.locator('#edge-summary')).to_contain_text('No crawler run checks')
        page.click('#edge-reset')
        expect(page.locator('#edge-find')).to_be_enabled()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.select_option('#edge-measure', 'firewall')
        expect(page.locator('#edge-plot button:disabled')).to_have_count(2)
        expect(page.locator('#edge-plot button:last-child')).to_have_attribute('title', '2026-12-27 · 4 firewall events · partial')
        page.select_option('#edge-measure', 'requests')
        expect(page.locator('#edge-checks')).to_contain_text('Render checks')
        page.click('.check-mix button')
        expect(page.locator('#edge-table ol')).to_contain_text('45 requests')
        page.click('.check-cache button:first-child >> nth=0')
        expect(page.locator('#edge-table')).to_contain_text('carecompass/data/latest.json')
        page.select_option('#edge-measure','ownBytes')
        expect(page.locator('#edge-plot button:last-child')).to_have_attribute('title', '2026-12-27 · 310 kB · partial')
        page.click('#edge-story button')
        expect(page.locator('#edge-sort')).to_have_value('missing')
        page.click('#edge-table summary')
        expect(page.locator('#edge-table details[open] ol')).to_contain_text('10,800 missing')
        page.select_option('#edge-day', '2026-12-25')
        expect(page.locator('#edge-totals')).to_contain_text('N/A')
        page.click('#edge-plot button:last-child')
        expect(page.locator('#edge-day')).to_have_value('2026-12-27')
        expect(page.locator('#edge-story')).to_contain_text('5,400 of 5,500')
        for key in ['tools', 'watched', 'files', 'bots', 'errors', 'hours', 'cache', 'statuses', 'countries']:
            page.click('#edge-choices [data-key="'+key+'"]')
            expect(page.locator('#edge-table tbody')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), key
            if key == 'watched':
                page.select_option('#edge-sort', 'partialGets')
                expect(page.locator('#edge-table td').first).to_have_text('3')
        page.click('#edge-reset')
        expect(page.locator('#edge-summary')).to_contain_text('Unavailable')
        page.click('#edge-range [data-days="1"]')
        expect(page.locator('#edge-table')).to_contain_text('Canada')
        page.fill('#edge-find', 'Japan')
        expect(page.locator('#edge-summary')).to_contain_text('No matching rows')
        page.fill('#edge-start', '2026-12-26')
        page.fill('#edge-end', '2026-12-26')
        page.click('#edge-range button[type=submit]')
        expect(page.locator('#edge-status')).to_contain_text('No days archived')
        expect(page.locator('#edge-results')).to_be_hidden()
        page.click('nav a[href="#data-drawer"]')
        page.click('[data-dd-group="http"]')
        expect(page.locator('#dd-metrics')).to_contain_text('12,400')
        expect(page.locator('#dd-filter')).to_be_hidden()
        page.locator('#dd-slider').focus()
        page.keyboard.press('ArrowLeft')
        expect(page.locator('#dd-chart')).to_contain_text('No capture')
        page.click('[data-dd-chart="http-sweeps"]')
        expect(page.locator('#dd-chart')).to_contain_text('185 distinct records')
        page.select_option('#dd-series','http-sweeps-requests')
        expect(page.locator('#dd-chart')).to_contain_text('ShapBot')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        for key, group, text in [('verification', 'byAgent', 'ShapBot · Unclassified'),
                                 ('responses', 'statuses', '504'), ('firewall', 'networks', 'AS64500')]:
            page.click('[data-dd-chart="http-'+key+'"]')
            page.select_option('#dd-series', 'http-'+key+'-'+group)
            expect(page.locator('#dd-chart')).to_contain_text(text)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), key
        page.click('[data-dd-chart="http-large"]')
        expect(page.locator('#dd-chart')).to_contain_text('papers.columns.json.gz')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('[data-dd-chart="http-ownBytes"]')
        page.select_option('#dd-series','http-jobs-bytes')
        expect(page.locator('#dd-chart')).to_contain_text('Catalogue dates')
        page.click('[data-dd-group="browser"]')
        page.click('[data-dd-chart="browser-external"]')
        expect(page.locator('#dd-chart')).to_contain_text('Care Compass')
        page.click('[data-dd-chart="browser-lcpMs"]')
        expect(page.locator('#dd-chart')).to_contain_text('1,751')
        page.click('nav a[href="#tool-performance"]')
        expect(page.locator('#perf-numbers')).to_contain_text('Outside referrals')
        page.select_option('#perf-source','ChatGPT')
        expect(page.locator('#perf-list tbody tr')).to_have_count(1)
        page.click('#perf-list summary')
        expect(page.locator('#perf-list')).to_contain_text('ChatGPT · 3')
        expect(page.locator('#perf-list td').nth(3)).to_have_text('1')
        page.select_option('#perf-source','')
        page.select_option('#perf-order','inpMs')
        expect(page.locator('#perf-list tbody tr')).to_have_count(1)
        expect(page.locator('#perf-list')).to_contain_text('Care Compass')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('nav a[href="#crawler-directory"]')
        expect(page.locator('#radar-list')).to_contain_text('ShapBot')
        page.fill('#radar-find','parallel')
        expect(page.locator('#radar-list')).to_contain_text('Changed')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('[data-dd-group="website"]')
        expect(page.locator('#dd-filter')).to_be_visible()
        page.click('#sign-out')
        expect(page.locator('#edge-results')).to_have_count(0)
        assert not errors, errors
    finally:
        context.close()
