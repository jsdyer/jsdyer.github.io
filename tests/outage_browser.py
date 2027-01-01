"""Offline browser exercise of the published frame, including its CSP and real fetch retries."""
from pathlib import Path
import json
import re
from urllib.parse import urlsplit


def check_outage(browser):
    root = Path(__file__).resolve().parents[1] / 'dist'
    ctx = browser.new_context(service_workers='block')
    try:
        events = []
        origin = 'https://coolcode.ca'
        primary = 'https://intake.coolcode.ca/event'
        backup = 'https://coolcode-visitor-api.jeffdyer.workers.dev/event-backup'

        def intercept(route):
            req = route.request
            url = urlsplit(req.url)
            if req.url == origin + '/namewaves/':
                return route.fulfill(content_type='text/html', body='<iframe src="/metrics/bridge.html"></iframe>')
            if url.hostname == 'coolcode.ca' and url.path.startswith('/metrics/'):
                mime = 'text/javascript' if url.path.endswith('.mjs') else 'text/html'
                return route.fulfill(path=root / url.path[1:], content_type=mime)
            if req.url in (primary, backup):
                events.append((req.url, req.method, req.headers.get('content-type'), req.post_data))
                if len(events) == 1:
                    return route.abort()
                return route.fulfill(status=503 if req.url == primary else 202,
                                     headers={'Access-Control-Allow-Origin': origin})
            route.abort()

        ctx.route('**/*', intercept)
        page = ctx.new_page()
        page.goto(origin + '/namewaves/')
        page.wait_for_function("typeof window.frames[0].countToolEvent === 'function'", timeout=5000)
        with page.expect_response(backup, timeout=6000):
            page.evaluate("window.frames[0].countToolEvent({tool:'namewaves',type:'pageview'})")
        assert [row[0] for row in events] == [primary, primary, backup]
        assert events[0][1:] == events[1][1:] == events[2][1:]
        _, method, content, body = events[0]
        assert method == 'POST' and re.fullmatch('text/plain;cc=[a-f0-9-]{36}', content)
        assert json.loads(body)['tool'] == 'namewaves'
    finally:
        ctx.close()
