"""Exercise the built counter and bridge in an offline browser with every POST intercepted."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

ROOT = Path(os.getenv('OLD_WEB_DIST', Path(__file__).resolve().parents[1] / 'dist')).resolve()
BASE = 'https://coolcode.ca/topics/what-happened-to-old-websites/'
HALIFAX = '#evening=1999&city=cityhalifaxns'


def verify(browser, mode):
    ctx = browser.new_context(service_workers='block')
    events = []
    errors = []

    def local(route):
        request = route.request
        url = urlsplit(request.url)
        if request.method == 'POST':
            assert url.path == '/event' and not url.query
            assert 'referer' not in request.headers
            events.append(json.loads(request.post_data))
            return route.fulfill(status=204, headers={'Access-Control-Allow-Origin': 'https://coolcode.ca'})
        file = ROOT / url.path.lstrip('/')
        if url.path.endswith('/'):
            file /= 'index.html'
        if url.hostname == 'coolcode.ca' and ROOT in file.resolve().parents and file.is_file():
            return route.fulfill(path=file)
        return route.fulfill(body='{}', content_type='application/json')

    ctx.route('**/*', local)
    if mode != 'automation':
        # Local positive fixture. No requests from this context reach the network.
        ctx.add_init_script("Object.defineProperty(navigator, 'webdriver', {get:()=>false})")
    if mode == 'dnt':
        ctx.add_init_script("Object.defineProperty(navigator, 'doNotTrack', {get:()=>'1'})")
    if mode == 'gpc':
        ctx.add_init_script("Object.defineProperty(navigator, 'globalPrivacyControl', {get:()=>true})")
    page = ctx.new_page()
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(15000)
    page.goto(BASE + HALIFAX)
    expect(page.locator('#evDate')).to_contain_text('Halifax')
    page.wait_for_timeout(850)
    if mode in ('dnt', 'gpc'):
        assert events == [], events
    elif mode == 'automation':
        assert len(events) == 1 and events[0]['automated'] and events[0]['type'] == 'pageview'
    else:
        assert [item['type'] for item in events] == ['pageview', 'old-web'], events
        assert events[0]['page'] == '9be80506c7b5b08a'
        assert events[1] == dict(type='old-web', tool='site', experience='evening',
                                 open=True, year=1999, city='cityhalifaxns')
        page.select_option('#evCity', 'citytorontoon')
        page.wait_for_timeout(650)
        page.select_option('#evCity', 'cityhalifaxns')
        page.wait_for_timeout(650)
        page.click('#evCanada')
        expect(page.locator('#caYear')).to_have_value('1999')
        page.wait_for_timeout(650)
        page.select_option('#which', 'emoji')
        page.fill('#term', 'never send this string')
        page.fill('#when', '2002')
        page.click('#search button')
        page.wait_for_timeout(700)
        assert events[2:] == [
            dict(type='old-web', tool='site', experience='evening', city='citytorontoon'),
            dict(type='old-web', tool='site', experience='canada', open=True, year=1999),
            dict(type='old-web', tool='site', experience='explorer', open=True, year=2002)
        ], events
        page.reload()
        page.wait_for_timeout(820)
        assert len(events) == 6 and events[-1]['type'] == 'pageview' and events[-1]['nav'] == 'reload', events
    assert not errors, errors
    ctx.close()
    print('Counter verified', mode, flush=True)


if __name__ == '__main__':
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        for mode in ['normal', 'automation', 'dnt', 'gpc']:
            verify(browser, mode)
        browser.close()
