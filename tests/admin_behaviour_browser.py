"""Exercise the built owner page using synthetic local replies only."""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect
from traffic_browser import metrics_fixture


def capture(day):
    row = dict(day=day, partial=True, previous=False, sampled=True, closed=day.endswith('25'),
               through=day+'T08:15:00Z', captured=day+'T08:20:00Z', bots=[], races=[])
    row['from'] = day+'T06:00:00Z'
    if day.endswith('25'):
        return row
    row['bots'] = [
        dict(family='Second', requests=1, bytes=50, redirects=0, status={'200': 1}, success=1,
             feeds={}, directories={}, formats={'html': 1}),
        dict(family='First <script>', requests=111, bytes=20480, redirects=1, success=110, status={'200': 110, '301': 1},
             formats=dict(html=104, json=5, xml=1),
             directories=dict(flightweather=dict(listed=0, unlisted=100, distinct=100, hits=103,
                                                 repeats=3, returning=None, medianReturn=12)),
             feeds=dict(latest=dict(checks=1, median=None, bins=[0]*7+[1]+[0]*16)))]
    row['races'] = [dict(family=b['family'], tool='new-tool', since=row['from'], minutes=m)
                    for b, m in zip(row['bots'], [20, 4])]
    return row


def check_behaviour(browser, width=360, dist=None):
    base = 'https://coolcode.ca'
    collector = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
    dist = dist or Path(__file__).resolve().parents[1] / 'dist'
    context = browser.new_context(viewport={'width': width, 'height': 810})
    logs, errors = [], []
    token = 'local-test-only'
    mode = 200

    def serve(route):
        request = route.request
        url = urlsplit(request.url)
        if request.url.startswith(base+'/'):
            path = dist / url.path.strip('/')
            if path.is_dir():
                path /= 'index.html'
            if path.is_file():
                return route.fulfill(path=path, **({'content_type': 'text/javascript'} if path.suffix == '.mjs' else {}))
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
            if url.path == '/admin/behaviour':
                assert not request.header_value('Referer')
                query = parse_qs(url.query)
                logs.append(query)
                days = [capture(d) for d in ('2026-12-25', '2026-12-27') if query['start'][0] <= d <= query['end'][0]]
                return route.fulfill(status=mode, json=dict(version=1, days=days), headers=headers)
        if 'behaviour.json' in request.url or '/public/behaviour' in request.url:
            errors.append('requested delayed public data')
        return route.fulfill(status=404, headers=headers)

    try:
        context.route('**/*', serve)
        page = context.new_page()
        page.clock.set_fixed_time(datetime(2026, 12, 27, 9, tzinfo=timezone.utc))
        page.on('pageerror', lambda err: errors.append(str(err)))
        page.goto(base+'/admin/#crawler-behaviour')
        expect(page.locator('#unlock')).to_be_enabled()
        assert not logs
        page.fill('#owner-token', token)
        page.click('#unlock')
        study = page.locator('#cb-study')
        expect(study).to_contain_text('HTTP 301 × 1')
        expect(study).to_contain_text('First <script>')
        expect(study.locator('script')).to_have_count(0)
        expect(page.locator('#cb-status')).to_contain_text('Provisional · Partial coverage · Sampled')
        expect(page.locator('#cb-summary')).to_contain_text('2 names · 112 requests')
        expect(page.locator('#cb-studies button')).to_have_count(6)
        for key, text in [('gaps', 'Complete gap'), ('returns', 'Median return interval · 12 min'),
                          ('formats', 'JSON'), ('feeds', 'No interval'), ('races', '#2 · Second · 20 min')]:
            button = page.locator(f'#cb-studies [value={key}]')
            button.focus()
            button.press('Enter')
            expect(button).to_have_attribute('aria-pressed', 'true')
            expect(study).to_contain_text(text)
            assert page.locator('#cb-panel').evaluate('p=>p.scrollWidth<=p.clientWidth+1')
            if key == 'returns':
                expect(study).to_contain_text('3 estimated repeats')
                expect(study).to_contain_text('extra weight')
            if key == 'feeds':
                study.locator('summary').click()
                expect(study).to_contain_text('07:00 · 1')
        page.select_option('#cb-name', 'Second')
        expect(study).to_contain_text('#2 · Second')
        expect(study).not_to_contain_text('First <script>')
        page.click('#cb-studies [value=redirects]')
        expect(page.locator('#cb-summary')).to_contain_text('1 name · 1 request')
        page.click('#cb-days [value="2026-12-26"]')
        expect(page.locator('#cb-status')).to_contain_text('No capture')
        expect(study.locator('.cb-card')).to_have_count(0)
        page.click('#cb-days [value="2026-12-25"]')
        expect(page.locator('#cb-status')).to_contain_text('Closed')
        assert logs == [dict(start=['2026-12-25'], end=['2026-12-27'])]
        mode = 503
        page.click('#cb-today')
        expect(page.locator('#cb-status')).to_contain_text('Could not read')
        expect(page.locator('#cb-results')).to_be_hidden()
        mode = 200
        page.click('#cb-today')
        expect(study).to_contain_text('HTTP 200 × 1')
        mode = 403
        page.click('#cb-today')
        expect(page.locator('#unlock')).to_be_visible()
        expect(page.locator('#cb-results')).to_have_count(0)
        assert not errors, errors
    finally:
        context.close()
