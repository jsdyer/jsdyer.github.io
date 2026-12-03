"""Exercise the private postcard editor, credit trail and local PNG export."""
from pathlib import Path
import struct
from urllib.parse import urlsplit


def check_postcards(browser, base):
    url = base + '/v2/postcards/'
    page = browser.new_page(viewport={'width': 320, 'height': 780})
    errors, requests = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: requests.append(request.url))
    try:
        page.goto(url + '?card=toronto&mode=classic')
        page.wait_for_selector('#save:enabled')
        assert 'noindex' in page.locator('meta[name=robots]').get_attribute('content')
        assert 'plate 2' in page.locator('#picture').get_attribute('aria-label')
        assert page.locator('#source a').first.get_attribute('href').endswith('/front-street-rail-yards/')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        for key in ['island-1890', 'king-1884', 'yards-1890', 'rapids', 'niagara']:
            page.locator('#scene').select_option(key)
            page.wait_for_selector('#save:enabled')
        assert '2017659422' in page.locator('#picture').get_attribute('aria-label')
        assert page.locator('#source a').first.get_attribute('href').endswith('/stereo-desk/#bridge')
        page.locator('#message').fill('A private note')
        page.locator('#credit').fill('My signature')
        assert 'A private note' in page.locator('#picture').get_attribute('aria-label')
        assert 'private' not in page.url
        page.locator('#scene').select_option('own')
        assert page.locator('#save').is_disabled()
        sample = Path(__file__).resolve().parents[1] / 'v2/postcards/1s08056.jpg'
        before = len(requests)
        page.locator('#file').set_input_files(str(sample))
        page.wait_for_selector('#save:enabled')
        page.locator('#place').fill('Home')
        page.locator('#position').fill('75')
        assert 'Home' in page.locator('#picture').get_attribute('aria-label')
        assert page.locator('#blank').is_hidden()
        with page.expect_download() as saved:
            page.locator('#save').click()
        data = saved.value.path().read_bytes()
        assert data.startswith(b'\x89PNG') and struct.unpack('>II', data[16:24]) == (1800, 1200)
        assert not [u for u in requests[before:] if urlsplit(u).scheme in ('http', 'https')]
        page.emulate_media(media='print')
        assert page.locator('#picture').is_visible() and page.locator('.editor').is_hidden()
        assert not errors, errors
    finally:
        page.close()
