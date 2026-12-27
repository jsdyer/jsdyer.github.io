"""Optional Chromium checks against a local mirror of the three published tools.

Set ACTIVITY_MIRROR to the directory containing robotwatch/, domainalmanac/
and sharewareshelf/ with their JS and data. All requests are intercepted.
"""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
MIRROR = Path(os.environ['ACTIVITY_MIRROR']).resolve()
TOOLS = json.loads((ROOT / 'assets/activity-explorers.json').read_text(encoding='utf-8'))


def serve(route):
    url = urlsplit(route.request.url)
    assert route.request.method == 'GET'
    if url.netloc != 'coolcode.ca':
        return route.abort()
    if url.path == '/assets/activity-explorers.mjs':
        return route.fulfill(path=ROOT / url.path[1:], content_type='text/javascript')
    path = (MIRROR / url.path.strip('/')).resolve()
    if path.is_dir():
        path /= 'index.html'
    if MIRROR in path.parents and path.is_file() and url.path.split('/')[1] in TOOLS:
        return route.fulfill(path=path)
    return route.fulfill(status=404)


def check(browser, tool):
    context = browser.new_context(service_workers='block')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(6000)
    context.route('**/*', serve)
    page.goto(f'https://coolcode.ca/{tool}/')
    # Run the adapter in another realm, as the metrics iframe does.
    page.evaluate("""async ([tool, features]) => {
        const frame = document.createElement('iframe');
        frame.hidden = true;
        document.body.append(frame);
        const view = frame.contentWindow;
        const {explorers} = await view.Function('return import("/assets/activity-explorers.mjs")')();
        window.marks = [];
        for (const name of ['click','change','submit','input']) {
            document.addEventListener(name, e => {
                if (e.isTrusted) explorers(tool, e, (...args) => marks.push(args), features);
            }, true);
        }
    }""", [tool, TOOLS[tool]['features']])

    def seen(*args):
        page.wait_for_function('args => marks.some(a => JSON.stringify(a) === JSON.stringify(args))',
                               arg=args, timeout=9500)

    if tool == 'robotwatch':
        page.locator('#cases button.case:not(.study-entry)').first.click()
        page.click('#play')
        page.wait_for_function("marks.some(m => m[0] === 'replay')")
        page.locator('#plot button').last.click()
        assert ['replay-finished'] not in page.evaluate('marks')
        page.click('#play')
        seen('replay-finished')
        page.locator('#compare').press('ArrowDown')
        seen('compare')
        page.click('.rp-rules button[value=sitemap]')
        seen('pattern', 'sitemap')
        for _ in range(10):
            page.locator('#choices button').first.click()
            expect(page.locator('#next-quiz')).to_be_visible()
            if page.locator('#next-quiz').inner_text() == 'Play again':
                break
            page.click('#next-quiz')
        seen('quiz-finished')
    elif tool == 'domainalmanac':
        page.fill('#tld', 'private-input.example')
        page.click('#controls button[type=submit]')
        seen('comparison')
        assert ['comparison-ready'] not in page.evaluate('marks')
        page.fill('#tld', '.org')
        page.click('#controls button[type=submit]')
        seen('comparison-ready')
        seen('extension', 'org')
        page.locator('#period').press('Home')
        page.locator('#period').press('ArrowDown')
        page.locator('#period').press('ArrowDown')
        page.click('#metrics button[value=price_avg]')
        seen('period', 'month')
        seen('measure', 'average')
        assert ['extension', 'games'] not in page.evaluate('marks')
    else:
        page.locator('#speed').press('Home')
        for _ in range(3):
            page.locator('#speed').press('ArrowDown')
        seen('modem', 'kb53')
        page.click('#enqueue')
        seen('queue-add')
        page.click('#buddies')
        seen('queue-preset', 'im')
        page.click('#smallDisk')
        seen('floppy', 'fits')
        page.click('#fits')
        seen('budget-results', 'fit')
        page.fill('#q', 'private-input.example')
    for key, *choices in page.evaluate('marks'):
        feature = TOOLS[tool]['features'][key]
        assert all(value in feature['choices'] for value in choices)
    assert not errors, errors
    print('Passed', tool, flush=True)
    context.close()


if __name__ == '__main__':
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        for tool_id in TOOLS:
            check(browser, tool_id)
        browser.close()
