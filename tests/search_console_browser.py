"""Exercise both owner sign-in paths entirely against built files and synthetic data."""
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect
from traffic_browser import metrics_fixture

ORIGIN = 'https://coolcode.ca'
SERVICE = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
DIRECT = 'https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/search-console.json?ref=main'
SAVED = SERVICE + '/admin/saved/search-console'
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


def check_search_console(browser):
    dist = Path(__file__).resolve().parents[1] / 'dist'
    for saved in (False, True):
        context = browser.new_context(viewport={'width': 1280 if saved else 320, 'height': 860},
                                      service_workers='block')
        reads, leaks, errors = [], [], []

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
            page.click('#sign-out')
            expect(page.locator('#dashboard')).to_be_empty()
            assert not errors, errors
        finally:
            context.close()
