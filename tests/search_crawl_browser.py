"""Run the owner-only crawl panel against synthetic compressed archives, fully offline."""
import base64
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect
from search_console_browser import INSPECTION, ORIGIN, SAVED_INSPECTION, SERVICE
from traffic_browser import metrics_fixture


def archive_day(day):
    window = {'from': day + 'T09:00:00Z', 'until': day + 'T10:00:00Z', 'sampled': False}
    record = dict(day=day, partial=True, **window)
    if day == '2027-01-05':
        # This older capture has no verified web-only breakdown.
        record['verification'] = dict(**window, byAgent=[
            dict(family='Googlebot', category='Search Engine Crawler', requests=17)])
        record['bots'] = [dict(family='Googlebot', requests=29,
                               tools=[dict(tool='paygrid', requests=29, missing=0)])]
        record['discovery'] = [dict(family='Googlebot', label='Tool front page', requests=25)]
    else:
        at = day + 'T09:30:00Z'
        google = dict(requests=12, front=4, frontOk=4, deep=8, deepOk=6, ok=10, server=2)
        bing = dict(requests=37, front=37, frontOk=37, ok=37)
        record['searchCrawl'] = dict(**window, gapMs=0, agents=[
            dict(family='Googlebot', **google, hours=[dict(hour=9, **google)], tools=[
                dict(tool='atip', requests=4, front=4, frontOk=4, ok=4, last=at, lastFront=at),
                dict(tool='nightfinder', requests=8, deep=8, deepOk=6, ok=6, server=2, last=at)]),
            dict(family='Bingbot', **bing, hours=[dict(hour=9, **bing)], tools=[
                dict(tool='planetpapers', **bing, last=at, lastFront=at)])])
    return base64.b64encode(gzip.compress(json.dumps(record).encode())).decode()


TRACKED_PATH = '/paygrid/crawl-private-fixture/'


def inspections():
    discovered = '2027-01-02T09:00:00Z'
    crawled = '2027-01-04T09:00:00Z'
    stamp = '2027-01-06T09:00:00Z'
    reason = 'Discovered - currently not indexed'
    waiting = ['/atip/', '/paygrid/']
    progress = dict(schema=1, checks=[
        ['2027-01-02', '/paygrid/', 1, 0], ['2027-01-04', '/paygrid/', 1, 1],
        ['2027-01-06', '/atip/', 1, 0], ['2027-01-06', '/paygrid/', 2, 1]],
        journeys=[[TRACKED_PATH, discovered, crawled, stamp, 'google', stamp]] +
                 [[path, stamp, None, None, None, None] for path in waiting])
    return dict(schema=1, property='sc-domain:coolcode.ca', generated_at=stamp, inventory_at=stamp,
                quota=dict(date='2027-01-06', limit=2000, reserve=100, used=3),
                pages=[[path, True, stamp, 'NEUTRAL', reason, *[None] * 5, stamp, None]
                       for path in waiting] +
                      [['/nightfinder/crawl-private-fixture/', True, *[None] * 10],
                       [TRACKED_PATH, True, stamp, 'PASS', 'Submitted and indexed', crawled,
                        'SUCCESSFUL', 'ALLOWED', 'INDEXING_ALLOWED', 'self', stamp, None]],
                changes=[[TRACKED_PATH, crawled, stamp, 'NEUTRAL', 'PASS', 'Submitted and indexed']],
                days=[['2027-01-02', 1, 0, 1, 4, 0, 0, 0], ['2027-01-04', 1, 0, 1, 4, 0, 0, 0],
                      ['2027-01-06', 3, 1, 3, 4, 1, 0, 0]], progress=progress)


def check_search_crawl(browser):
    dist = Path(__file__).resolve().parents[1] / 'dist'
    for saved in (False, True):
        context = browser.new_context(viewport={'width': 1280 if saved else 320, 'height': 860},
                                      service_workers='block')
        reads, lookups, errors = [], [], []
        snapshot = inspections()
        # A later sitemap refresh did not return any new inspection verdicts.
        snapshot['generated_at'] = snapshot['inventory_at'] = '2027-01-07T11:30:00Z'
        rotation = dict(status='ready', planned_at='2027-01-06T08:50:00.000Z',
                        until='2027-01-06T08:42:00Z', sampled=True, watched=1, watched_visits=0,
                        eligible=2, priority=[[TRACKED_PATH, '2027-01-06T08:15:00Z', 304]],
                        confirmed=1, sample=0, oldest=1)
        snapshot['rotation'] = rotation

        def serve(route):
            req = route.request
            url = urlsplit(req.url)
            assert 'fixture-token' not in req.url and 'crawl-private-fixture' not in req.url
            assert 'crawl-private-fixture' not in (req.post_data or '')
            if req.url.startswith(ORIGIN + '/'):
                assert not req.header_value('Authorization')
                file = dist / url.path.strip('/')
                if file.is_dir():
                    file /= 'index.html'
                if file.is_file():
                    return route.fulfill(path=file, **({'content_type': 'text/javascript'} if file.suffix == '.mjs' else {}))
            headers = {'Access-Control-Allow-Origin': ORIGIN, 'Access-Control-Allow-Credentials': 'true',
                       'Access-Control-Allow-Headers': 'Authorization, Content-Type, X-CoolCode-Session',
                       'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS'}
            if req.method == 'OPTIONS':
                return route.fulfill(status=204, headers=headers)
            if req.url == SERVICE + '/admin/session':
                return route.fulfill(json={}, headers=headers)
            if req.url.startswith(SERVICE + '/admin/stats?'):
                return route.fulfill(json=metrics_fixture(req.url), headers=headers)
            if req.url.startswith(SERVICE + '/admin/edge?') or req.url in (INSPECTION, SAVED_INSPECTION):
                assert req.method == 'GET' and not req.header_value('Referer')
                assert req.header_value('Authorization') == (None if saved else 'Bearer fixture-token')
                assert req.header_value('X-CoolCode-Session') == ('1' if saved else None)
                if url.path == '/admin/edge':
                    args = parse_qs(url.query)
                    start, end = args['start'][0], args['end'][0]
                    reads.append((start, end))
                    packed = [archive_day(d) for d in ['2027-01-05', '2027-01-06'] if start <= d <= end]
                    return route.fulfill(json=dict(start=start, end=end, first='2026-12-25', packed=packed),
                                         headers=headers)
                lookups.append(req.url)
                return route.fulfill(body=gzip.compress(json.dumps(snapshot).encode()), headers=headers)
            return route.fulfill(status=503, headers=headers)

        try:
            context.route('**/*', serve)
            page = context.new_page()
            page.clock.set_fixed_time(datetime(2027, 1, 7, 12, tzinfo=timezone.utc))
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.goto(ORIGIN + '/admin/' + ('#search-crawl' if saved else ''))
            expect(page.locator('#unlock')).to_be_enabled()
            assert not reads and not lookups
            page.set_checked('#remember-owner', saved)
            page.fill('#owner-token', 'fixture-token')
            page.click('#unlock')
            expect(page.locator('#dashboard')).to_be_visible()
            if not saved:
                assert not reads
                page.click('nav[aria-label="Admin navigation"] a[href="#search-crawl"]')
            expect(page.locator('#gc-results')).to_be_visible()
            expect(page.locator('#gc-family')).to_have_value('Googlebot')
            expect(page.locator('#gc-period')).to_have_value('7')
            expect(page.locator('#gc-metrics')).to_contain_text('12')
            expect(page.locator('#gc-hours button')).to_have_count(24)
            expect(page.locator('#gc-hours button:disabled')).to_have_count(23)
            page.locator('#gc-hours button').nth(9).click()
            expect(page.locator('#gc-hour')).to_contain_text('12')
            expect(page.locator('#gc-legacy')).to_contain_text('Pay Grid')
            tools = page.locator('#gc-tools')
            expect(tools).to_contain_text('ATIP Records Explorer')
            expect(tools).to_contain_text('Nightfinder')
            expect(tools).not_to_contain_text('Pay Grid')
            page.fill('#gc-search', 'night')
            expect(tools).to_contain_text('Nightfinder')
            expect(tools).not_to_contain_text('ATIP Records Explorer')
            page.fill('#gc-search', '')
            for mode, included, excluded in [('errors', 'Nightfinder', 'ATIP Records Explorer'),
                                             ('front', 'ATIP Records Explorer', 'Nightfinder'),
                                             ('deep', 'Nightfinder', 'ATIP Records Explorer')]:
                page.select_option('#gc-filter', mode)
                expect(tools).to_contain_text(included)
                expect(tools).not_to_contain_text(excluded)
            page.select_option('#gc-filter', 'all')
            page.select_option('#gc-family', 'Bingbot')
            expect(page.locator('#gc-metrics')).to_contain_text('37')
            expect(page.locator('#ip-panel')).to_be_hidden()
            expect(tools).to_contain_text('Planet Papers')
            expect(tools).not_to_contain_text('Nightfinder')
            page.select_option('#gc-family', 'Googlebot')
            assert reads == [('2027-01-01', '2027-01-07')] and not lookups
            after = page.locator('#gc-filter option[value="after"]')
            expect(after).to_have_js_property('disabled', True)
            page.click('#gc-compare')
            expect(after).to_have_js_property('disabled', False)
            expect(page.locator('#gc-index-note')).to_contain_text('Latest verdict 2027-01-06 09:00 UTC')
            page.select_option('#gc-filter', 'after')
            expect(tools).to_contain_text('ATIP Records Explorer')
            expect(tools).to_contain_text('Discovered - currently not indexed')
            expect(tools).to_contain_text('Fetched since inspection')
            expect(tools).not_to_contain_text('Pay Grid')
            page.select_option('#gc-filter', 'discovered')
            expect(tools).to_contain_text('Pay Grid')
            expect(tools).to_contain_text('1 discovered')
            expect(tools).not_to_contain_text('Nightfinder')
            page.select_option('#gc-filter', 'unseen')
            page.click('#gc-next')
            expect(page.locator('#gc-count')).to_contain_text('21–40')
            page.click('#gc-prev')
            expect(page.locator('#gc-count')).to_contain_text('1–20')
            page.fill('#gc-search', 'atip')
            expect(tools).not_to_contain_text('ATIP Records Explorer')
            page.fill('#gc-search', 'paygrid')
            expect(tools).to_contain_text('Pay Grid')
            assert lookups == [SAVED_INSPECTION if saved else INSPECTION]

            # The comparison has already loaded the private inspection report.
            # Switching tool and stage must not send URLs to a second endpoint.
            page.locator('#ip-panel > summary').click()
            expect(page.locator('#ip-status')).to_contain_text('Latest verdict 2027-01-06 09:00 UTC')
            expect(page.locator('#ip-end')).to_have_value('2027-01-06')
            cards = page.locator('#ip-cards')
            expect(cards).to_be_visible()
            page.locator('#ip-queue > summary').click()
            status = page.locator('#ip-queue-status')
            priority = page.locator('#ip-priority')
            expect(status).to_contain_text('2027-01-06 08:50 UTC')
            expect(status).to_contain_text('2027-01-06 08:42 UTC (sampled)')
            expect(status).to_contain_text('1 prioritized after visits, 1 with a Search Console verdict')
            expect(priority.locator('li code')).to_have_text(TRACKED_PATH)
            expect(priority).to_contain_text('2027-01-06 08:15 UTC · HTTP 304')
            expect(priority.locator('a')).to_have_count(0)
            first_step = cards.locator('button').filter(has_text='Discovered to crawled')
            expect(first_step.locator('b')).to_have_text('1')
            expect(first_step).to_contain_text('2d')
            expect(cards).to_contain_text('4d')
            for date in ('2027-01-04', '2027-01-06'):
                expect(page.locator('#ip-days')).to_contain_text(date)
            expect(page.locator('#ip-tools')).to_contain_text('Pay Grid')
            paths = page.locator('#ip-paths')
            expect(paths).to_contain_text('/atip/')
            page.select_option('#ip-tool', 'paygrid')
            expect(paths).not_to_contain_text('/atip/')
            expect(paths.locator('tbody tr')).to_have_count(2)
            page.select_option('#ip-step', 'full')
            expect(paths).to_contain_text(TRACKED_PATH)
            expect(paths.locator('tbody tr')).to_have_count(1)
            page.fill('#ip-find', 'crawl-private-fixture')
            expect(paths).to_contain_text(TRACKED_PATH)
            assert lookups == [SAVED_INSPECTION if saved else INSPECTION]
            assert page.locator('#search-crawl').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            state = page.evaluate('JSON.stringify([localStorage, sessionStorage, location.href])')
            assert 'crawl-private-fixture' not in state and 'fixture-token' not in state
            # A missing or damaged optional plan must never hide history or keep stale paths.
            for selection, message in [
                ({**rotation, 'priority': [['/<img>/', '2027-01-06T08:15:00Z', 200]]}, 'incomplete'),
                ({**rotation, 'status': 'unavailable', 'priority': [], 'eligible': 0,
                  'confirmed': 0, 'sample': 1}, 'Googlebot visits were unavailable'),
                (None, 'No recheck selection')]:
                snapshot['rotation'] = selection
                page.click('#ip-refresh')
                expect(status).to_contain_text(message)
                expect(priority).to_be_empty()
                expect(cards).to_be_visible()
                expect(paths).to_contain_text(TRACKED_PATH)
            page.fill('#gc-search', '')
            page.select_option('#gc-filter', 'all')
            page.select_option('#gc-period', '1')
            expect(page.locator('#gc-headline')).to_contain_text('No detailed coverage')
            expect(page.locator('#gc-detail')).to_be_hidden()
            assert reads[-1] == ('2027-01-07', '2027-01-07')
            page.select_option('#gc-period', '30')
            expect(page.locator('#gc-detail')).to_be_visible()
            assert reads[-1] == ('2026-12-25', '2027-01-07')
            with page.expect_response(lambda response: response.url.startswith(SERVICE + '/admin/edge?')):
                page.click('#gc-refresh')
            assert reads[-1] == reads[-2]
            page.click('#sign-out')
            expect(page.locator('#dashboard')).to_be_empty()
            expect(page.locator('#ip-paths')).to_have_count(0)
            assert not errors, errors
        finally:
            context.close()
