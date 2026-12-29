"""Rotate first-party browser tools through a small, signed-out render check.

This is separate from both HTML delivery and a tool-specific visitor task.
Locally run python3 scripts/render_checks.py ferryrecord priceatlas with Chrome
on PATH and Playwright from tests/browser-requirements.txt. The hosted observer
uses a private child environment and a fresh installation of that same pin.
"""
import argparse
import asyncio
from contextlib import suppress
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from time import monotonic
from urllib.parse import unquote, urlsplit

from delivery_checks import ORIGIN
from replay_litmus import WIDTHS, save_progress
from visitor_checks import ROOT, command, complete

BATCH = 24
RECHECKS = 4
BUDGET = 105
WORKERS = 3
SLUG = re.compile(r'[a-z0-9][a-z0-9-]*')
MESSAGES = {
    'load': 'Tool route, script or stylesheet could not load.',
    'task': 'Check visible content, page identity or a startup error.',
    'layout': 'The page extends beyond the viewport.',
    'timeout': 'The browser timed out opening the tool.',
    'unavailable': 'The browser sample was interrupted or unavailable.',
    'retry': 'Rendered after a retry.',
    'pass': 'Visible content and page width checked. No task or source verification.',
}


def record(checked_at, screens):
    # Derive safe text here. Do not forward remote content, diagnostics or previous notes.
    detail = next(text for key, text in MESSAGES.items() if key in screens.values())
    return dict(checked_at=checked_at, screens=screens, detail=detail)


def eligible(tool):
    slug = tool.get('id')
    return (tool.get('access') == 'browser' and tool.get('hosting') != 'external'
            and isinstance(slug, str) and SLUG.fullmatch(slug)
            and tool.get('url') in ('/' + slug + '/', ORIGIN + '/' + slug + '/'))


def observe(tools, previous, now):
    """Run one oldest-first batch. Never give unsampled routes a new timestamp."""
    previous = previous if isinstance(previous, dict) else {}
    results, order = {}, []
    for tool in tools:
        if not eligible(tool):
            continue
        slug = tool['id']
        old = previous.get(slug)
        checked = datetime.min.replace(tzinfo=timezone.utc)
        if isinstance(old, dict) and complete(old.get('screens')):
            try:
                at = datetime.fromisoformat(old['checked_at'])
                if at.tzinfo and at <= now:
                    checked = at
                    results[slug] = record(at.isoformat(), old['screens'])
            except (KeyError, ValueError, TypeError, OverflowError):
                pass
        order.append((checked, slug))
    # A brief network or browser outage should not cost an entire rotation.
    # Keep at least 20 oldest slots even if all known pages had trouble.
    ordered = [slug for _, slug in sorted(order)]
    retry = [slug for slug in ordered if slug in results and
             {'timeout', 'load', 'retry', 'unavailable'}.intersection(results[slug]['screens'].values())]
    # After the first sweep, use unused retry slots to verify layout and
    # startup fixes. Preserve the original sample until a browser actually retests it.
    if len(results) == len(order):
        retry.extend(slug for checked, slug in sorted(order)
                     if (now-checked).total_seconds() >= 3600
                     and {'layout', 'task'}.intersection(results[slug]['screens'].values())
                     and slug not in retry)
    selected = list(dict.fromkeys(retry[:RECHECKS] + ordered))[:BATCH]
    if selected:
        try:
            updates = browser_results(selected)
        except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
            print('::warning::Render batch unavailable. Earlier sample times remain in use.')
        else:
            stamp = now.astimezone(timezone.utc).isoformat()
            for slug, screens in updates.items():
                results[slug] = record(stamp, screens)
    return results


def browser_results(selected):
    deadline = monotonic() + BUDGET
    chrome = shutil.which('google-chrome') or shutil.which('chromium')
    if not chrome:
        raise OSError('No browser installed')
    with tempfile.TemporaryDirectory(prefix='tool-render-') as temp:
        packages = Path(temp) / 'packages'
        output = Path(temp) / 'screens.json'
        env = {'PATH': os.environ['PATH'], 'HOME': temp, 'TMPDIR': temp, 'LANG': 'C.UTF-8'}
        install = [sys.executable, '-I', '-m', 'pip', '--isolated', '--disable-pip-version-check',
                   'install', '--quiet', '--only-binary=:all:', '--target', str(packages),
                   '-r', str(ROOT / 'tests/browser-requirements.txt')]
        if command(install, temp, env.copy(), min(40, BUDGET)):
            raise OSError('Browser dependency unavailable')
        env.update(PYTHONPATH=str(packages), CHROMIUM_PATH=chrome, PYTHONNOUSERSITE='1')
        remaining = deadline - monotonic() - 2  # leave time to validate and clean up
        if remaining <= 0:
            raise OSError('No browser time remaining')
        try:
            code = command([sys.executable, str(Path(__file__).resolve()), '--output', str(output),
                            *selected], temp, env, remaining)
            if code:
                raise ValueError('Browser process failed')
        except subprocess.TimeoutExpired:
            # Only rows started by this run enter the checkpoint. A stalled route
            # rotates to the back of the queue even if both widths were interrupted.
            print('::warning::Render time limit reached. Unstarted routes remain due.')
        if output.stat().st_size > 8192:
            raise ValueError('Oversized render results')
        data = json.loads(output.read_text(encoding='utf-8'))
        if (not isinstance(data, dict) or not data or set(data) - set(selected)
                or not all(complete(pair) for pair in data.values())):
            raise ValueError('Invalid render results')
        return data


def allowed(request, target):
    """No forms, frames, external sites, private routes or heavyweight media."""
    url = urlsplit(request.url)
    path = unquote(url.path)
    if (request.method != 'GET' or url.scheme != 'https' or url.netloc != 'coolcode.ca'
            or path.lstrip('/').split('/', 1)[0] in ('metrics', 'admin', 'api', 'cdn-cgi')
            or '%' in path or '\\' in path or '//' in path or '..' in path.split('/')):
        return False
    if request.resource_type == 'document':
        return request.url == target
    return request.resource_type in ('script', 'stylesheet', 'font', 'fetch', 'xhr')


RENDER = """() => {
    const visible = el => el && el.getClientRects().length > 0 &&
        getComputedStyle(el).visibility !== 'hidden' && getComputedStyle(el).opacity !== '0';
    const main = document.querySelector('main,[role="main"]') || document.body;
    const content = Array.from(main.querySelectorAll(
        'h1,h2,p,button,input,textarea,select,canvas,svg,table,[role="heading"]'
    )).some(el => visible(el) && (el.matches('input,textarea,select,canvas,svg') || el.innerText?.trim()));
    return {content, width: document.documentElement.scrollWidth <= innerWidth + 1};
}"""


async def screen(browser, slug, width):
    context = await browser.new_context(viewport={'width': width, 'height': 860},
                                        user_agent=f'CoolCodeCheck/1.0 HeadlessChrome/{browser.version} (render)',
                                        service_workers='block', accept_downloads=False,
                                        extra_http_headers={'Sec-GPC': '1'})
    target = ORIGIN + '/' + slug + '/'
    errors = set()

    async def serve(route):
        if allowed(route.request, target):
            await route.continue_()
        else:
            await route.abort()

    async def inspect_response(event):
        # Chromium pauses at the response headers before following a redirect.
        # A normal Playwright route alone only checks the first URL in a chain.
        options = {'requestId': event['requestId']}
        status = event.get('responseStatusCode', 0)
        if event['resourceType'] in ('Script', 'Stylesheet') and status >= 300:
            errors.add('load')
        with suppress(Exception):  # the page may already have closed
            if 300 <= status < 400:
                await session.send('Fetch.failRequest', {**options, 'errorReason':'BlockedByClient'})
            else:
                await session.send('Fetch.continueRequest', options)

    try:
        await context.add_init_script("""Object.defineProperty(navigator, 'globalPrivacyControl', {get:()=>true});
            addEventListener('submit', event=>event.preventDefault(), true);""")
        await context.route('**/*', serve)
        await context.route_web_socket('**/*', lambda socket: socket.close())
        page = await context.new_page()
        page.on('pageerror', lambda _: errors.add('task'))
        session = await context.new_cdp_session(page)
        session.on('Fetch.requestPaused', inspect_response)
        await session.send('Fetch.enable', {'patterns':[{'urlPattern':'https://coolcode.ca/*', 'requestStage':'Response'}]})
        response = await page.goto(target, wait_until='domcontentloaded', timeout=10000)
        if not response or response.status != 200:
            return 'load'
        # Some data tools build the first panel after fetching multiple files.
        # Recheck only an empty first paint within the existing screen budget.
        for delay in (400, 300, 500, 800):
            await page.wait_for_timeout(delay)
            shape = await page.evaluate(RENDER)
            if errors or shape['content']:
                break
        address = urlsplit(page.url)
        if 'load' in errors:
            return 'load'
        if (errors or not shape['content'] or address.scheme != 'https'
                or address.netloc != 'coolcode.ca' or address.path != '/' + slug + '/'):
            return 'task'
        return 'pass' if shape['width'] else 'layout'
    except Exception as error:
        return 'timeout' if type(error).__name__ == 'TimeoutError' else 'load'
    finally:
        await context.close()


async def sample(browser, selected, output):
    results = {}
    queue = iter(selected)

    async def attempt(slug, width):
        try:
            return await asyncio.wait_for(screen(browser, slug, width), timeout=13)
        except asyncio.TimeoutError:
            return 'timeout'
        except Exception:
            return 'unavailable'

    async def worker():
        for slug in queue:
            screens = results[slug] = {str(w): 'unavailable' for w in WIDTHS}
            save_progress(output, results)
            for width in WIDTHS:
                result = await attempt(slug, width)
                screens[str(width)] = result
                save_progress(output, results)
                if result in ('load', 'timeout'):
                    again = await attempt(slug, width)
                    if again != 'unavailable':
                        screens[str(width)] = 'retry' if again == 'pass' else again
                        save_progress(output, results)

    await asyncio.gather(*(worker() for _ in range(WORKERS)))
    return results


async def main():
    from playwright.async_api import async_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tools', nargs='+')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if len(args.tools) > BATCH or any(not SLUG.fullmatch(key) for key in args.tools):
        parser.error('Supply up to 24 browser tool identifiers')
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH')
                                            or shutil.which('google-chrome') or shutil.which('chromium'))
        with tempfile.TemporaryDirectory() as temp:
            results = await sample(browser, args.tools, args.output or Path(temp) / 'samples.json')
            if not args.output:
                print(json.dumps(results, indent=2))
        await browser.close()


if __name__ == '__main__':
    asyncio.run(main())
