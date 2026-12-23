"""Exercise persistent sign-in with the real dashboard and a local collector fixture."""
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect
from traffic_browser import metrics_fixture
from drawer_browser import history_fixture


def check_owner_session(browser):
    base = 'https://coolcode.ca'
    service = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
    dist = Path(__file__).resolve().parents[1] / 'dist'
    context = browser.new_context()
    grants = []
    logins = []
    offline = False
    token = 'local-test-only'
    cookie = '__Host-cc_owner=' + 'a' * 64
    flags = '; Secure; HttpOnly; Path=/; SameSite=None; Partitioned; Max-Age='

    def serve(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.url.startswith(base + '/'):
            file = dist / path.strip('/')
            if file.is_dir():
                file = file / 'index.html'
            if file.is_file():
                route.fulfill(path=file, **({'content_type': 'text/javascript'} if file.suffix == '.mjs' else {}))
                return
        if not req.url.startswith(service + '/admin/'):
            route.fulfill(status=404)
            return
        headers = {'Access-Control-Allow-Origin': base, 'Access-Control-Allow-Credentials': 'true',
                   'Access-Control-Allow-Headers': 'Authorization, Content-Type, X-CoolCode-Session',
                   'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS'}
        if req.method == 'OPTIONS':
            route.fulfill(status=204, headers=headers)
            return
        assert req.header_value('X-CoolCode-Session') == '1'
        if path == '/admin/session' and req.method == 'POST':
            logins.append(req.header_value('Authorization'))
            if logins[-1] != 'Bearer ' + token:
                route.fulfill(status=401, headers=headers)
                return
            grants.append(cookie)
            headers['Set-Cookie'] = cookie + flags + '2592000'
            route.fulfill(json={}, headers=headers)
            return
        assert not req.header_value('Authorization')
        if path == '/admin/session' and req.method == 'DELETE':
            if offline:
                route.fulfill(status=503, headers=headers)
                return
            grants.clear()
            headers['Set-Cookie'] = '__Host-cc_owner=' + flags + '0'
            route.fulfill(status=204, headers=headers)
        elif not grants or cookie not in (req.header_value('Cookie') or ''):
            route.fulfill(status=401, headers=headers)
        elif path == '/admin/stats':
            route.fulfill(json=metrics_fixture(req.url), headers=headers)
        elif path == '/admin/saved/drawer-history':
            route.fulfill(json=history_fixture(), headers=headers)
        else:
            route.fulfill(status=503, headers=headers)

    try:
        context.route('**/*', serve)
        page = context.new_page()
        page.goto(base + '/admin/')
        page.check('#remember-owner')
        page.fill('#owner-token', token)
        page.click('#unlock')
        expect(page.locator('#dashboard')).to_be_visible()
        saved = next(c for c in context.cookies() if c['name'] == '__Host-cc_owner')
        assert saved['httpOnly'] and saved['secure'] and saved['expires'] > 0
        assert token not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
        page.reload()
        expect(page.locator('#dashboard')).to_be_visible()
        page.click('#data-drawer > details > summary')
        page.click('[data-dd-group="history"]')
        expect(page.locator('#dd-metrics')).to_contain_text('54,321')
        other = context.new_page()
        other.goto(base + '/admin/')
        expect(other.locator('#dashboard')).to_be_visible()
        assert logins == ['Bearer ' + token]
        offline = True
        other.click('#sign-out')
        expect(other.locator('#forget-owner')).to_be_visible()
        expect(page.locator('#dashboard')).to_be_hidden()
        offline = False
        other.click('#forget-owner')
        expect(other.locator('#unlock')).to_be_enabled()
        assert not grants
        page.reload()
        expect(page.locator('#unlock')).to_be_enabled()
        expect(page.locator('#dashboard')).to_be_hidden()
        assert not any(c['name'] == '__Host-cc_owner' for c in context.cookies())
    finally:
        context.close()
