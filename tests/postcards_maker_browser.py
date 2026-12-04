"""Check the unlisted illustrated card, its source trail and private note."""
import struct
from urllib.parse import urljoin


def check_fact_postcards(browser, base):
    page = browser.new_page(viewport=dict(width=320, height=780))
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append(request.url))
    try:
        page.goto(base + "/v2/fact-postcards/?mode=classic")
        assert "noindex" in page.get_attribute('meta[name=robots]', 'content')
        page.wait_for_selector('#pc-save')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        first = page.get_attribute('#pc-proof', 'href')
        page.click('#pc-random')
        assert page.get_attribute('#pc-proof', 'href') != first
        page.select_option('#pc-topic', label='Halifax lakes')
        page.select_option('#pc-fact', 'lakes-chocolate-august')
        page.check('#pc-scene input[value=north]')
        page.fill('#pc-note', 'Private souvenir')
        proof = page.get_attribute('#pc-proof', 'href')
        assert proof == '/facts/lakes/#lakes-chocolate-august'
        assert '/lakeprofiles/' in page.get_attribute('#pc-record', 'href')
        assert 'LakeWatchers' in page.get_attribute('#pc-source', 'href')
        label = page.get_attribute('#pc-card', 'aria-label')
        assert all(word in label for word in ['Private souvenir', 'Aurora', proof, '11.6'])
        with page.expect_download() as saved:
            page.click('#pc-save')
        data = saved.value.path().read_bytes()
        assert data.startswith(b'\x89PNG') and struct.unpack('>II', data[16:24]) == (1800, 1200)
        blank = urljoin(page.url, page.get_attribute('#pc-blank', 'href'))
        assert 'Private' not in blank and not any('Private' in url for url in requests)
        page.goto(blank)
        assert page.get_attribute('#pc-proof', 'href') == proof
        assert page.is_checked('#pc-scene input[value=north]')
        assert page.input_value('#pc-note') == ''
        page.emulate_media(media='print')
        assert page.is_visible('#pc-card') and page.is_hidden('.pc-controls')
        assert not errors, errors
    finally:
        page.close()
