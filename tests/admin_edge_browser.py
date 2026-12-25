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
    return dict(day=day, **{'from': day+'T07:00:00Z'}, until=day+'T08:00:00Z', sampled=limited,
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
                return route.fulfill(json=metrics_fixture(request.url), headers=headers)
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
        page.click('#edge-story button')
        expect(page.locator('#edge-sort')).to_have_value('missing')
        page.click('#edge-table summary')
        expect(page.locator('#edge-table ol')).to_contain_text('10,800 missing')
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
        page.click('[data-dd-chart="http-large"]')
        expect(page.locator('#dd-chart')).to_contain_text('papers.columns.json.gz')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('[data-dd-group="website"]')
        expect(page.locator('#dd-filter')).to_be_visible()
        page.click('#sign-out')
        expect(page.locator('#edge-results')).to_have_count(0)
        assert not errors, errors
    finally:
        context.close()
