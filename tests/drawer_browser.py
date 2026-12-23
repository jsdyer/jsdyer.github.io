"""Exercise the private Data Drawer with the owner fixture and no external requests."""
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect
from traffic_browser import metrics_fixture


def check_drawer(browser):
    base = 'https://coolcode.ca'
    collector = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
    dist = Path(__file__).resolve().parents[1] / 'dist'
    context = browser.new_context(viewport={'width': 360, 'height': 800})
    token = 'local-test-only'
    periods, github = [], []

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
                periods.append(parse_qs(url.query)['days'][0])
                route.fulfill(json=metrics_fixture(request.url), headers=headers)
            elif url.path == '/admin/reports':
                route.fulfill(json={'reports': []}, headers=headers)
            else:
                route.fulfill(status=503, headers=headers)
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

        slider = page.locator('#dd-slider')
        slider.press('Home')
        page.click('#dd-pin')
        change = page.locator('#dd-change')
        original = change.text_content()
        slider.press('End')
        expect(change).to_be_visible()
        expect(change).not_to_have_text(original)
        page.select_option('#dd-period', '30')
        expect(slider).to_have_attribute('max', '29')
        assert '30' in periods and not github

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

        page.click('#sign-out')
        expect(page.locator('#gate')).to_be_visible()
        expect(page.locator('#dashboard')).to_be_empty()
        expect(preview).to_have_count(0)
        assert token not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
        assert len(github) == 2
    finally:
        context.close()
