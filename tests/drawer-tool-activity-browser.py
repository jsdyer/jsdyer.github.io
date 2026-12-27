"""Exercise all five owner reports with intercepted reads and no analytics writes."""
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


def fixture(days):
    end = date(2026, 12, 30)
    report = dict(days=days, through=end.isoformat(), availableFrom='2026-12-27', tools=[])
    report['from'] = (end - timedelta(days=days - 1)).isoformat()
    for tool, title, opens, uses in [
        ('businessbench', 'Business Bench', 31, 16),
        ('importtrail', 'Import Trail', 24, 12),
        ('robotwatch', 'Robot Watch', 9, 8),
        ('domainalmanac', 'Domain Market Almanac', 16, 4),
        ('gamblingregulatorwatch', 'Gambling Regulator Watch', 7, 2),
        ('sharewareshelf', 'Shareware Shelf', 2, 2),
    ]:
        if days == 365:
            report['availableFrom'] = None
            opens = uses = 0
        features = [dict(id='open', label='Explore sample', count=uses, choices=[])]
        if tool == 'robotwatch':
            features.extend([
                dict(id='play', label='Start quiz', count=uses, choices=[]),
                dict(id='done', label='Finish quiz', count=uses // 2, finishes='play', choices=[]),
            ])
        if uses and tool == 'businessbench':
            features[0]['choices'] = [dict(id=str(n), label='Option '+str(n), count=n) for n in range(1, 12)]
        if uses and tool == 'domainalmanac':
            features[0]['choices'] = [dict(id='ca', label='.ca', count=4)]
        report['tools'].append(dict(id=tool, title=title, opens=opens, uses=uses, features=features))
    return report


def check(browser, width):
    page = browser.new_page(viewport={'width': width, 'height': 850}, service_workers='block')
    page.set_default_timeout(10000)
    errors, calls = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))

    def serve(route):
        req = route.request
        url = urlsplit(req.url)
        headers = {'Access-Control-Allow-Origin': 'https://coolcode.ca', 'Access-Control-Allow-Credentials': 'true',
                   'Access-Control-Allow-Headers': 'X-CoolCode-Session, Authorization'}
        if req.method == 'OPTIONS':
            return route.fulfill(status=204, headers=headers)
        assert req.method == 'GET'
        if url.path == '/admin/tool-activity':
            assert req.header_value('X-CoolCode-Session') == '1'
            assert not req.header_value('Referer')
            days = int(parse_qs(url.query)['days'][0])
            assert url.query == f'days={days}'
            calls.append(days)
            return route.fulfill(headers=headers, json=fixture(days))
        assert url.hostname == 'coolcode.ca'
        if url.path == '/admin/':
            return route.fulfill(body=HTML, content_type='text/html')
        path = ROOT / url.path.strip('/')
        if path.suffix in {'.mjs', '.css', '.js'} and ROOT in path.resolve().parents and path.is_file():
            return route.fulfill(path=path)
        return route.fulfill(status=404)

    try:
        page.route('**/*', serve)
        page.goto('https://coolcode.ca/admin/')
        page.evaluate("history.replaceState(null, '', '#dd-tool-activity')")
        if width == 1280:
            # Simulate a browser that already expanded the target of the incoming fragment.
            page.evaluate("document.querySelector('#data-drawer > details').open = true")
        page.evaluate("""async () => {
          const {initializeDrawer}=await import('/admin/data-drawer.mjs');
          window.controller=new AbortController();
          initializeDrawer([],{signal:controller.signal, saved:true, token:''},null,()=>{});
        }""")
        if width != 1280:
            assert not calls
            page.click('#data-drawer > details > summary')
        report = page.locator('#dd-tool-activity-report')
        content = report.locator('#dd-activity-content')
        expect(report).to_be_visible()
        expect(page.locator('#dd-filter')).to_be_hidden()
        expect(report).to_contain_text('Earlier dates have no coverage')
        expect(content.locator('li').first).to_contain_text('Business Bench')
        expect(content.locator('li').first.locator('strong')).to_have_text('16')
        expect(report.locator('dd')).to_have_text(['89', '44', '8'])

        def switch(title):
            report.get_by_role('button', name=title, exact=True).press('Enter')
            expect(report.locator('h5')).to_contain_text(title)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert report.evaluate('e => e.scrollWidth <= e.clientWidth')

        switch('Tool breakdown')
        expect(content.locator('h6')).to_have_count(6)
        content.locator('summary').first.click()
        expect(content.locator('li').first).to_be_visible()
        report.get_by_label('Filter by tool').select_option('robotwatch')
        expect(content.locator('h6')).to_have_count(1)
        switch('Completion rates')
        expect(content).to_contain_text('50%')
        expect(content).to_contain_text('4 finished · 8 started')
        switch('Hidden gems')
        expect(report.get_by_label('Filter by tool')).to_be_hidden()
        expect(content.locator('h6')).to_have_text('Robot Watch')
        expect(content).to_contain_text('88.9%')
        switch('Popular selections')
        expect(content).to_contain_text('No preset choices')
        report.get_by_label('Filter by tool').select_option('')
        expect(content.locator('li').first).to_contain_text('Option 11')
        content.get_by_role('button', name='Next').click()
        expect(content.locator('li')).to_have_count(1)
        content.get_by_label('Compare choices within').select_option(index=1)
        expect(content.locator('li')).to_contain_text('.ca')
        assert calls == [7]
        page.locator('[data-dd-group=catalogue]').click()
        expect(report).to_have_count(0)
        page.click('#dd-tool-activity')
        expect(content.locator('li')).to_contain_text('.ca')
        assert calls == [7]
        for days in [30, 90, 365]:
            page.select_option('#dd-period', str(days))
            expect(report).to_contain_text(fixture(days)['from'])
        expect(content).to_contain_text('No preset choices')
        expect(report).to_contain_text('Waiting for the first activity data')
        switch('Completion rates')
        expect(content).to_contain_text('No starts')
        switch('Hidden gems')
        expect(content).to_contain_text('Waiting for at least two')
        switch('Most used features')
        expect(content).to_contain_text('No feature uses')
        page.click('#dd-refresh')
        expect(report).to_be_visible()
        assert calls == [7, 30, 90, 365, 365]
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
