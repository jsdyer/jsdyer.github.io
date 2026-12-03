"""Check the standalone pot against the same six records used by the full exhibit."""
from pathlib import Path
import json
import re


def check_garden(browser, base):
    html = (Path(__file__).resolve().parents[1] / 'templates/v2-lights.html').read_text()
    records = json.loads(re.search(r'id="lh-data">([^<]+)', html)[1])
    page = browser.new_page(viewport={'width': 320, 'height': 760}, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + '/v2/garden/?mode=classic')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.wait_for_selector('#first')
        pot = page.frame_locator('iframe')
        buttons = pot.locator('#station option')
        assert buttons.count() == len(records)
        assert pot.locator('html').evaluate('el => el.scrollHeight <= 250 && el.scrollWidth <= 250')
        assert 'noindex' in pot.locator('meta[name="robots"]').get_attribute('content')
        assert pot.locator('.mast,.mode-picker,[data-print]').count() == 0
        for slug, light in records.items():
            page.locator('#first').select_option(slug)
            assert pot.locator('#station').input_value() == slug
            assert pot.locator('#name').text_content() == light['name']
            assert pot.locator('#colour').text_content() == f"{light['colour']} · {light['period']:g} s cycle"
            assert pot.locator('#official').get_attribute('href') == light['official']
            assert f"LL {light['number']} · {light['edition']}" in pot.locator('#official').text_content()
            record = 'https://coolcode.ca/lightkeeper/records/' + slug + '/'
            assert pot.locator('#record').get_attribute('href') == record
            code = page.locator('#code').input_value()
            assert record in code and '/v2/garden/light/#' + slug in code
            assert 'no-referrer' in code and '<script' not in code
            assert pot.locator('#play').inner_text() == 'Play'
            elapsed = 0
            for i, seconds in enumerate(light['durations']):
                pot.locator('#phase').evaluate("(el,n) => {el.value=n; el.dispatchEvent(new Event('input'))}", elapsed)
                assert pot.locator('#lamp').is_visible() == (i % 2 == 0)
                assert ('Dark' if i % 2 else 'Lit') in pot.locator('#clock').inner_text()
                elapsed += seconds
        pot.locator('#station').select_option('pac-386')
        assert page.locator('#first').input_value() == 'pac-386'
        pot.locator('#play').press('Enter')
        assert pot.locator('#play').inner_text() == 'Pause'
        pot.locator('#proof').press('Enter')
        assert pot.locator('dialog').is_visible()
        assert pot.locator('#play').inner_text() == 'Play'
        pot.locator('dialog button').press('Escape')
        assert not pot.locator('dialog').is_visible()
        page.locator('#format').select_option('link')
        assert '<iframe' not in page.locator('#code').input_value()
        page.goto(base + '/v2/garden/light/#pac-386')
        assert page.locator('#station').input_value() == 'pac-386'
        assert not errors, errors
    finally:
        page.close()

    static = browser.new_page(java_script_enabled=False)
    try:
        static.goto(base + '/v2/garden/light/')
        assert static.locator('#record').is_visible()
        assert static.locator('noscript a').is_visible()
    finally:
        static.close()
