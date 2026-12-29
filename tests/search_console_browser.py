"""Exercise both owner sign-in paths entirely against built files and synthetic data."""
from datetime import date, timedelta
import gzip
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect
from traffic_browser import metrics_fixture

ORIGIN = 'https://coolcode.ca'
SERVICE = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
DIRECT = 'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/search-console.json?ref=main'
SAVED = SERVICE + '/admin/saved/search-console'
INSPECTION = DIRECT.replace('search-console.json','url-inspection.json.gz')
SAVED_INSPECTION = SERVICE + '/admin/saved/url-inspection'
TERM = '<b data-sc-test>scfixture-' + 'longword' * 10 + '</b>'


def fixture():
    days = []
    for offset in range(-7, 8):
        early = offset <= 0
        when = date(2026, 12, 26) + timedelta(days=offset)
        site = [15, 200, 4] if early else [7, 150, 6]
        if not offset:
            site = [20, 400, 3]  # Excluded only in the V2+ comparison.
        days.append(dict(
            date=when.isoformat(), site=site, limited=[],
            tools=[['nightfinder', 10, 100, 2], ['atip', 1, 20, 8]] if early else
                  [['nightfinder', 2, 45, 9], ['atip', 4, 75, 4]],
            queries=[[TERM, 5, 40, 3], ['lost phrase', 1, 10, 4]] if early else
                    [[TERM, 1, 15, 8], ['fresh phrase', 1, 10, 1]],
            pairs=[['nightfinder', 'fixture moon phase', 5, 40, 3], ['atip', 'fixture record', 1, 15, 8]] if early else
                  [['nightfinder', 'fixture moon phase', 1, 15, 8], ['atip', 'fixture record', 3, 60, 4]],
        ))
    return dict(version=1, generated='2027-01-05T15:17:00Z', days=days)


def inspections():
    first, now = '2027-01-02T10:00:00Z', '2027-01-07T11:00:00Z'
    path = '/scfixture-' + 'deep-' * 25 + '/'
    refreshed = '2027-01-07T23:29:00Z'
    return dict(schema=1, property='sc-domain:coolcode.ca', generated_at=refreshed, inventory_at=refreshed,
                quota=dict(date='2027-01-07', limit=2000, reserve=100, used=14),
                pages=[[path, True, now, 'NEUTRAL', TERM, first, 'SUCCESSFUL', 'ALLOWED',
                        'INDEXING_ALLOWED', 'other', now, None],
                       *[[f'/new/{index}/', True, *[None] * 10] for index in range(14)]],
                changes=[[path, first, now, 'PASS', 'NEUTRAL', TERM]],
                days=[['2027-01-07', 1, 0, 1, 15, 0, 1, 0]])


def check_search_console(browser):
    dist = Path(__file__).resolve().parents[1] / 'dist'
    for saved in (False, True):
        context = browser.new_context(viewport={'width': 1280 if saved else 320, 'height': 860},
                                      service_workers='block')
        reads, leaks, errors, lookups = [], [], [], []

        def serve(route):
            req = route.request
            path = urlsplit(req.url).path
            if 'scfixture-' in req.url or 'scfixture-' in (req.post_data or ''):
                leaks.append(req.url)
            if req.url.startswith(ORIGIN + '/'):
                file = dist / path.strip('/')
                if file.is_dir():
                    file /= 'index.html'
                if file.is_file():
                    route.fulfill(path=file, **({'content_type': 'text/javascript'} if file.suffix == '.mjs' else {}))
                    return
            headers = {'Access-Control-Allow-Origin': ORIGIN, 'Access-Control-Allow-Credentials': 'true',
                       'Access-Control-Allow-Headers': 'Authorization, Content-Type, X-CoolCode-Session',
                       'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS'}
            if req.method == 'OPTIONS':
                route.fulfill(status=204, headers=headers)
            elif req.url in (INSPECTION, SAVED_INSPECTION):
                assert req.method == 'GET' and not req.header_value('Referer')
                assert req.header_value('Authorization') == (None if saved else 'Bearer fixture-token')
                assert req.header_value('X-CoolCode-Session') == ('1' if saved else None)
                lookups.append(req.url)
                if len(lookups) == 1:
                    route.fulfill(body=gzip.compress(json.dumps(inspections()).encode()), headers=headers)
                else:
                    route.fulfill(status=503, headers=headers)
            elif req.url in (DIRECT, SAVED):
                assert req.method == 'GET' and not req.header_value('Referer')
                assert req.header_value('Authorization') == (None if saved else 'Bearer fixture-token')
                assert req.header_value('X-CoolCode-Session') == ('1' if saved else None)
                reads.append(req.url)
                if len(reads) == 1:
                    route.fulfill(json=fixture(), headers=headers)
                else:
                    route.fulfill(status=503, headers=headers)
            elif req.url == SERVICE + '/admin/session':
                route.fulfill(json={}, headers=headers)
            elif req.url.startswith(SERVICE + '/admin/stats?'):
                route.fulfill(json=metrics_fixture(req.url), headers=headers)
            else:
                route.fulfill(status=503, headers=headers)

        try:
            context.route('**/*', serve)
            page = context.new_page()
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.goto(ORIGIN + '/admin/' + ('#search-console' if saved else ''))
            assert not reads
            page.set_checked('#remember-owner', saved)
            page.fill('#owner-token', 'fixture-token')
            page.click('#unlock')
            expect(page.locator('#dashboard')).to_be_visible()
            if not saved:
                assert not reads
                page.click('nav[aria-label="Admin navigation"] a[href="#search-console"]')
            expect(page.locator('#sc-body')).to_be_visible()
            assert reads == [SAVED if saved else DIRECT]
            impressions = page.locator('#sc-metrics button[data-metric="impressions"]')
            expect(impressions).to_contain_text('1,600')
            plot = page.locator('#sc-plot')
            expect(plot.locator('svg').first).to_be_visible()
            slider = plot.locator('input[type="range"]')
            slider.press('Home')
            expect(slider).to_have_value(slider.get_attribute('min') or '0')
            expect(plot.locator('output')).to_contain_text('Dec 19, 2026')
            slider.press('End')
            expect(plot.locator('output')).to_contain_text('Jan 2, 2027')
            queries = page.locator('#sc-queries')
            expect(queries).to_contain_text(TERM)
            expect(queries.locator('[data-sc-test]')).to_have_count(0)
            expect(queries).not_to_contain_text('lost phrase')
            queries.locator('li button').first.click()
            expect(plot.locator('h4')).to_contain_text(TERM)
            assert page.locator('#search-console').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            plot.get_by_role('button', name='Clear term').click()
            page.select_option('#sc-movement', 'missing')
            expect(queries).to_contain_text('lost phrase')
            expect(queries).to_contain_text('No row')
            expect(queries).not_to_contain_text(TERM)
            page.select_option('#sc-movement', 'new')
            expect(queries).to_contain_text('fresh phrase')
            page.select_option('#sc-movement', 'up')
            expect(page.locator('#sc-tools')).to_contain_text('ATIP Records Explorer')
            page.select_option('#sc-movement', 'down')
            page.locator('#sc-tools button').filter(has_text='Nightfinder').first.click()
            expect(page.locator('#sc-tool')).to_have_value('nightfinder')
            expect(queries).to_contain_text('fixture moon phase')
            expect(queries).not_to_contain_text('fixture record')
            page.locator('#sc-metrics button[data-metric="position"]').click()
            expect(queries).to_contain_text('fixture moon phase')
            page.select_option('#sc-tool', '')
            impressions.click()
            page.select_option('#sc-compare', 'release')
            expect(page.locator('#sc-date-field')).to_be_hidden()
            expect(page.locator('#sc-period')).to_contain_text('Dec 19')
            expect(page.locator('#sc-period')).to_contain_text('Dec 27')
            expect(impressions).to_contain_text('1,400')
            expect(impressions).to_contain_text('1,050')
            expect(page.locator('#sc-drill')).to_be_visible()
            assert page.locator('#search-console').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            assert len(reads) == 1 and not leaks
            assert 'scfixture-' not in page.evaluate('JSON.stringify([localStorage,sessionStorage,location.href])')
            page.click('#sc-refresh')
            expect(page.locator('#sc-status')).to_contain_text('last loaded report')
            expect(impressions).to_contain_text('1,400')
            assert not lookups
            page.click('nav[aria-label="Admin navigation"] a[href="#url-inspection"]')
            expect(page.locator('#ui-body')).to_be_visible()
            expect(page.locator('#ui-status')).to_contain_text('Latest verdict 2027-01-07 11:00 UTC')
            expect(page.locator('#ui-status')).to_contain_text('Inventory 2027-01-07 23:29 UTC')
            assert lookups == [SAVED_INSPECTION if saved else INSPECTION]
            expect(page.locator('#ui-matches')).to_contain_text('1–12 of 15')
            page.click('#ui-next')
            expect(page.locator('#ui-matches')).to_contain_text('13–15 of 15')
            page.click('#ui-prev')
            page.click('#ui-trend summary')
            page.fill('#ui-find', 'scfixture-')
            expect(page.locator('#ui-hint')).to_contain_text('Matching pages')
            page.click('#ui-counts [data-mode=excluded]')
            page.fill('#ui-find', 'scfixture-')
            page.click('#ui-rows summary')
            expect(page.locator('#ui-rows')).to_contain_text('Another URL')
            expect(page.locator('#ui-rows')).to_contain_text(TERM)
            expect(page.locator('#ui-rows [data-sc-test]')).to_have_count(0)
            assert page.locator('#search-console').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            page.select_option('#ui-filter', 'dropped')
            expect(page.locator('#ui-rows')).to_contain_text('Dropped out')
            expect(page.locator('#ui-rows')).to_contain_text('2027-01-02 10:00 UTC')
            assert not leaks and len(lookups) == 1
            assert 'scfixture-' not in page.evaluate('JSON.stringify([localStorage,sessionStorage,location.href])')
            page.click('#ui-refresh')
            expect(page.locator('#ui-status')).to_contain_text('last loaded results')
            expect(page.locator('#ui-rows')).to_contain_text('Dropped out')
            page.click('#sign-out')
            expect(page.locator('#dashboard')).to_be_empty()
            assert not errors, errors
        finally:
            context.close()
