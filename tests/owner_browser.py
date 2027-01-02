"""Exercise persistent sign-in with the real dashboard and a local collector fixture."""
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect
from traffic_browser import metrics_fixture
from drawer_browser import history_fixture


CONNECTION = dict(id='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', current=True, family=4,
                  created=1798502400000, expires=1798588800000)
MANUAL = dict(id='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', current=False, family=6,
              created=1798502460000, expires=0)


def exercise_ip_exclusions(page, requests):
    assert not requests  # A local browser preference never requests an IP rule.
    choice = page.locator('#exclude-browser')
    panel = page.locator('#ip-exclusions')
    status = panel.get_by_role('status')
    submit = panel.get_by_role('button', name='Mark IP as mine')
    panel.locator('summary').click()
    expect(panel).to_contain_text('seven UTC dates')
    expect(panel).to_contain_text('reopen signed-in Admin from each matching IP')
    expect(status).to_have_text('No active IP rules.')
    submit.click()
    expect(status).to_contain_text('This IP is marked as yours for every browser')
    expect(panel.locator('li')).to_contain_text('IPv4 · This connection')
    expect(panel.locator('li')).to_contain_text('Expires')
    expect(choice).to_be_checked()
    choice.uncheck()
    expect(panel.locator('li')).to_have_count(1)
    storage = 'JSON.stringify([localStorage,sessionStorage])'
    before = page.evaluate(storage)
    panel.get_by_label('IP to mark').select_option('add')
    panel.get_by_label('Duration').select_option('0')
    address = panel.get_by_label('IPv4 or IPv6')
    address.fill(' 2001:db8::17 ')
    submit.click()
    expect(panel.locator('li')).to_have_count(2)
    expect(panel.locator('li').first).to_contain_text('Until removed')
    expect(address).to_have_value('')
    assert '2001:db8' not in panel.inner_text() and '2001:db8' not in page.url
    assert page.evaluate(storage) == before
    panel.get_by_role('button', name='Remove IPv4').click()
    expect(status).to_contain_text('This connection does not match')
    expect(panel.locator('li')).to_contain_text('IPv6')
    panel.get_by_role('button', name='Remove IPv6').click()
    expect(status).to_have_text('Rule removed. No active IP rules.')
    expect(choice).not_to_be_checked()
    assert page.evaluate(storage) == before
    choice.check()
    assert requests == [None, dict(action='current', days=1),
                        dict(action='add', days=0, address='2001:db8::17'),
                        dict(action='remove', id=CONNECTION['id']), dict(action='remove', id=MANUAL['id'])]


def check_owner_session(browser):
    base = 'https://coolcode.ca'
    service = 'https://api.coolcode.ca'
    dist = Path(__file__).resolve().parents[1] / 'dist'
    context = browser.new_context()
    grants = []
    logins = []
    ip_requests = []
    rules = []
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
        elif path == '/admin/ip-exclusions':
            assert req.url == service + path and not req.header_value('Referer')
            if req.method == 'GET':
                ip_requests.append(None)
            else:
                assert req.method == 'POST' and req.header_value('Content-Type') == 'application/json'
                data = req.post_data_json
                ip_requests.append(data)
                if data['action'] == 'remove':
                    rules[:] = [r for r in rules if r['id'] != data['id']]
                else:
                    rules.insert(0, CONNECTION if data['action'] == 'current' else MANUAL)
            route.fulfill(json=dict(available=True, rules=rules), headers=headers)
        elif path == '/admin/saved/drawer-history':
            route.fulfill(json=history_fixture(), headers=headers)
        else:
            route.fulfill(status=503, headers=headers)

    try:
        context.route('**/*', serve)
        page = context.new_page()
        page.goto(base + '/admin/')
        # A previously saved sign-in preference survives the API host change.
        # Its old host-only cookie cannot travel to the new API.
        page.evaluate("localStorage.setItem('coolcode:admin:remember', 'yes')")
        page.reload()
        expect(page.locator('#sign-in-status')).to_contain_text('Please sign in again.')
        expect(page.locator('#unlock')).to_be_enabled()
        assert not page.evaluate("localStorage.getItem('coolcode:admin:remember')")
        assert not logins
        page.check('#remember-owner')
        page.fill('#owner-token', token)
        page.click('#unlock')
        expect(page.locator('#dashboard')).to_be_visible()
        saved = next(c for c in context.cookies() if c['name'] == '__Host-cc_owner')
        assert saved['domain'] == 'api.coolcode.ca'
        assert saved['httpOnly'] and saved['secure'] and saved['expires'] > 0
        assert token not in page.evaluate('JSON.stringify([localStorage,sessionStorage])')
        page.reload()
        expect(page.locator('#dashboard')).to_be_visible()
        page.click('#data-drawer > details > summary')
        page.click('[data-dd-group="history"]')
        expect(page.locator('#dd-metrics')).to_contain_text('54,321')
        other = context.new_page()
        other.goto(base + '/admin/#my-traffic')
        expect(other.locator('#dashboard')).to_be_visible()
        assert logins == ['Bearer ' + token]
        # This setting belongs to the profile and remains independent of the owner session.
        choice = other.get_by_role('checkbox', name='Mark this browser as mine')
        expect(choice).not_to_be_checked()
        expect(other.locator('#exclude-browser-status')).to_contain_text('Hide my traffic')
        other.locator('#my-traffic > details > summary').click()
        expect(other.locator('#my-traffic')).to_contain_text('Tool growth or Data Drawer → Growth')
        other.evaluate("""() => {
          const write = Storage.prototype.setItem;
          Storage.prototype.setItem = function(key, value) {
            if (key === 'coolcode:exclude-browser') throw new Error('blocked');
            return write.call(this, key, value);
          };
        }""")
        choice.click()
        expect(choice).not_to_be_checked()
        expect(other.locator('#exclude-browser-status')).to_contain_text('Could not save')
        page.check('#exclude-browser')
        expect(choice).to_be_checked()
        expect(other.locator('#exclude-browser-status')).to_contain_text('New visits still count')
        other.reload()
        expect(choice).to_be_checked()
        choice.uncheck()
        expect(page.locator('#exclude-browser')).not_to_be_checked()
        assert not page.evaluate("localStorage.getItem('coolcode:exclude-browser')")
        choice.check()
        expect(page.locator('#exclude-browser')).to_be_checked()
        exercise_ip_exclusions(other, ip_requests)
        other.evaluate("""() => {
          const read = Storage.prototype.getItem;
          Storage.prototype.getItem = function(key) {
            if (key === 'coolcode:exclude-browser') throw new Error('blocked');
            return read.call(this, key);
          };
        }""")
        other.evaluate("window.dispatchEvent(new StorageEvent('storage', {key:'coolcode:exclude-browser'}))")
        expect(choice).to_be_disabled()
        expect(other.locator('#exclude-browser-status')).to_contain_text('Cannot check')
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
        assert page.evaluate("localStorage.getItem('coolcode:exclude-browser')") == '1'
    finally:
        context.close()
