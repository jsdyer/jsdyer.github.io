"""Exercise the private Old Web report with synthetic counts and intercepted requests only."""
import os
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHELL = (ROOT / 'admin/index.html').read_text(encoding='utf-8')
DRAWER = SHELL[SHELL.index('<section id="data-drawer">'):SHELL.index('<section id="traffic">')]
HTML = f"""<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="/assets/desk.css"><link rel="stylesheet" href="/admin/data-drawer.css">
<main>{DRAWER}</main>"""


def check(browser, width):
    page = browser.new_page(viewport={'width': width, 'height': 850}, service_workers='block')
    page.set_default_timeout(10000)
    errors, calls = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    labels = {'cityhalifaxns': 'Halifax, NS', 'cityquebecqc': 'Québec, QC'}
    labels.update({f'citytest{i}on': f'Community {i}, ON' for i in range(9)})

    def serve(route):
        req = route.request
        url = urlsplit(req.url)
        origin = 'https://coolcode.ca'
        headers = {'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Credentials': 'true',
                   'Access-Control-Allow-Headers': 'X-CoolCode-Session, Authorization'}
        if req.method == 'OPTIONS':
            return route.fulfill(status=204, headers=headers)
        assert req.method == 'GET'
        if url.path == '/admin/old-web':
            assert req.header_value('X-CoolCode-Session') == '1'
            assert not req.header_value('Referer')
            days = int(parse_qs(url.query)['days'][0])
            calls.append(days)
            through = date(2026, 12, 26)
            return route.fulfill(headers=headers, json={
                'days': days, 'from': (through - timedelta(days=days - 1)).isoformat(),
                'through': through.isoformat(), 'availableFrom': '2026-12-26',
                'experiences': [{'id': 'canada', 'opens': 3}, {'id': 'evening', 'opens': 10},
                                {'id': 'explorer', 'opens': 5}],
                'years': [{'experience': 'evening', 'year': 1999, 'count': 6},
                          {'experience': 'canada', 'year': 1999, 'count': 1},
                          {'experience': 'canada', 'year': 1948, 'count': 2}],
                'cities': [{'experience': 'evening', 'city': key, 'count': 8 if key == 'cityhalifaxns' else 1}
                           for key in labels]})
        assert url.hostname == 'coolcode.ca'
        if url.path == '/admin/':
            return route.fulfill(body=HTML, content_type='text/html')
        if url.path == '/assets/old-web/data/choice-cities.json':
            assert not req.header_value('Authorization') and not url.query
            return route.fulfill(json=labels)
        path = ROOT / url.path.strip('/')
        if path.suffix in {'.mjs', '.css', '.js'} and ROOT in path.resolve().parents and path.is_file():
            return route.fulfill(path=path)
        return route.fulfill(status=404)

    try:
        page.route('**/*', serve)
        page.goto('https://coolcode.ca/admin/')
        page.evaluate("history.replaceState(null, '', '#dd-old-web')")
        page.evaluate("""async () => {
          const {initializeDrawer}=await import('/admin/data-drawer.mjs');
          window.controller=new AbortController();
          initializeDrawer([],{signal:controller.signal, saved:true, token:''},null,()=>{});
        }""")
        assert not calls
        page.click('#data-drawer > details > summary')
        report = page.locator('#dd-old-web-report')
        expect(report).to_be_visible()
        expect(page.locator('#dd-filter')).to_be_hidden()
        expect(report.locator('[data-experience]').first).to_contain_text('An Evening Online')
        expect(report.get_by_role('list', name='Years').locator('strong').first).to_have_text('7')
        expect(report).to_contain_text('Earlier days have no coverage')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        report.get_by_role('button', name='Next').click()
        expect(report).to_contain_text('9–11 of 11 places')
        report.get_by_label('Find a place').fill('quebec')
        expect(report).to_contain_text('Québec, QC')
        expect(report).not_to_contain_text('Halifax, NS')
        report.locator('[data-experience=canada]').press('Enter')
        expect(report).to_contain_text('No place choices recorded')
        report.locator('[data-experience=evening]').press('Space')
        expect(report.get_by_role('list', name='Years').locator('strong').first).to_have_text('6')
        report.locator('[data-experience=explorer]').press('Space')
        expect(report).to_contain_text('The archive search has a year filter')
        report.get_by_role('button', name='Show all').click()
        assert calls == [7]
        page.select_option('#dd-period', '30')
        expect(report).to_contain_text('2026-11-27')
        page.click('#dd-refresh')
        expect(report).to_be_visible()
        assert calls == [7, 30, 30]
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.evaluate('controller.abort()')
        expect(report).to_have_count(0)
        assert not errors, errors
    finally:
        page.close()


if __name__ == '__main__':
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        for width in (320, 390, 768, 1280):
            check(browser, width)
            print('Passed', width, flush=True)
        browser.close()
