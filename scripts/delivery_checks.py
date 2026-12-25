"""Check the public HTML delivered at each browser tool's own catalogue route.

One small read per tool per day, including tools without data feeds. No scripts,
subresources, cookies, credentials, redirects or external sites. A pass confirms
page identity and basic structure only. Visitor tasks check rendered behaviour.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException
import re
from time import monotonic
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from check_payload import decode_body

ORIGIN = 'https://coolcode.ca'
READ_LIMIT = 128 * 1024
TIMEOUT = 8
BUDGET = 48
WORKERS = 10
NO_SAMPLE = 'No page sample within the time budget.'
PASSED = 'HTTP 200 · Canonical URL matched. Title and page content present.'
PREFIX = 'HTTP 200 · Canonical URL matched. Title and page content present in the first 128 KiB.'
ERROR_TITLE = re.compile(r'^(?:40[134]|5\d\d|error \d{3}|page not found|not found|'
                         r'access denied|just a moment|attention required|bad gateway|'
                         r'service unavailable|gateway time.?out|redirecting)\b', re.I)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Page(HTMLParser):
    def __init__(self, slug):
        super().__init__()
        self.slug = slug
        self.canonicals = []
        self.titles = []
        self.heading = ''
        self.in_title = self.in_heading = self.body = self.closed = False
        self.redirect = self.control = self.main = self.wrong_id = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'link' and 'canonical' in (attrs.get('rel') or '').lower().split():
            self.canonicals.append(attrs.get('href'))
        elif tag == 'title' and not self.body:
            self.in_title = True
            self.titles.append('')
        elif tag == 'meta' and (attrs.get('http-equiv') or '').strip().lower() == 'refresh':
            self.redirect = True
        elif tag == 'body':
            self.body = True
            self.wrong_id |= attrs.get('data-tool-id', self.slug) != self.slug
        elif tag == 'h1':
            self.in_heading = True
        elif tag == 'main' or attrs.get('role') == 'main':
            self.main = True
        elif tag in ('button', 'select', 'textarea', 'canvas') or (
                tag == 'input' and attrs.get('type') != 'hidden'):
            self.control = True

    def handle_data(self, text):
        if self.in_title:
            self.titles[-1] += text
        if self.in_heading:
            self.heading += text

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False
        elif tag == 'h1':
            self.in_heading = False
        elif tag in ('body', 'html'):
            self.closed = True


def inspect_page(slug, payload):
    sample = len(payload) > READ_LIMIT
    page = Page(slug)
    page.feed(payload[:READ_LIMIT].decode('utf-8', errors='replace'))
    if page.redirect:
        return 'failed', 'The page requests another navigation.'
    if page.wrong_id or (page.canonicals and page.canonicals != [ORIGIN + '/' + slug + '/']):
        return 'failed', 'The page identity or canonical URL differs from the tool route.'
    if any(ERROR_TITLE.match(s.strip()) for s in [*page.titles, page.heading]):
        return 'failed', 'The route returned an error or challenge page.'
    if len(page.titles) != 1 or not page.titles[0].strip() or not page.body:
        return ('unknown', 'Page structure unavailable in the sample.') if sample else (
            'failed', 'The document lacks a distinct title or page body.')
    if not sample and not page.closed:
        return 'unknown', 'The page may have ended before all its content arrived.'
    if not page.canonicals:
        return 'unknown', 'The sample has no canonical URL to confirm the tool.'
    if not page.heading.strip() and not (page.main and page.control):
        return 'unknown', 'The sample has no heading or interactive main section.'
    return 'pass', PREFIX if sample else PASSED


def http_result(code):
    if code in (401, 403, 429):
        return 'unknown', f'HTTP {code} · Access or rate limit prevented the check.'
    if 300 <= code < 400:
        return 'failed', f'HTTP {code} · The tool route redirected. No redirect was followed.'
    return 'failed', f'HTTP {code} · The tool page did not return a complete response.'


def check(slug, deadline):
    if monotonic() >= deadline:
        return 'unknown', NO_SAMPLE
    url = ORIGIN + '/' + slug + '/'
    request = Request(url, headers={'User-Agent': 'CoolCode delivery check (+https://coolcode.ca/)',
                                    'Accept': 'text/html', 'Accept-Encoding': 'gzip'})
    try:
        with build_opener(NoRedirect).open(request, timeout=TIMEOUT) as response:
            if response.geturl() != url:
                return 'failed', 'The final address differs from the tool route.'
            if response.status != 200:
                return http_result(response.status)
            if response.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'text/html':
                return 'failed', 'The tool route did not serve HTML.'
            encodings = response.headers.get_all('Content-Encoding', ['identity'])
            if len(encodings) != 1 or encodings[0].lower() not in ('identity', 'gzip'):
                return 'unknown', 'The page used an unexpected encoding.'
            lengths = response.headers.get_all('Content-Length', [])
            if len(lengths) > 1 or (lengths and not re.fullmatch('[0-9]{1,16}', lengths[0])):
                return 'unknown', 'The response length could not be verified.'
            body = bytearray()
            while len(body) <= READ_LIMIT:
                if monotonic() >= deadline:
                    return 'unknown', NO_SAMPLE
                block = response.read1(READ_LIMIT + 1 - len(body))
                if not block:
                    break
                body.extend(block)
            if lengths and len(body) != min(int(lengths[0]), READ_LIMIT + 1):
                return 'failed', 'The tool page ended before its advertised length.'
            return inspect_page(slug, decode_body(body, encodings[0], READ_LIMIT, sample=True))
    except HTTPError as exc:
        exc.close()
        return http_result(exc.code)
    except (HTTPException, OSError, ValueError, AssertionError):
        # Never include remote content, exception text or headers in public reports.
        return 'unknown', 'The monitor could not retrieve or parse the page.'


def reusable(row, now):
    if not isinstance(row, dict) or row.get('state') not in ('pass', 'failed', 'unknown'):
        return False
    detail = row.get('detail')
    if not isinstance(detail, str) or not detail or len(detail) > 120 or detail == NO_SAMPLE:
        return False
    if row['state'] == 'pass' and detail not in (PASSED, PREFIX):
        return False
    try:
        age = now - datetime.fromisoformat(row['checked_at'].replace('Z', '+00:00'))
    except (KeyError, AttributeError, ValueError, TypeError, OverflowError):
        return False
    return timedelta(0) <= age < timedelta(hours=24 if row['state'] == 'pass' else 4)


def observe(tools, previous, now, fresh=False):
    """Return the last observation per tool, keeping reused timestamps intact."""
    deadline = monotonic() + BUDGET
    stamp = now.astimezone(timezone.utc).isoformat()
    previous = previous if isinstance(previous, dict) else {}
    results, due = {}, []

    def record(slug, state, detail):
        results[slug] = {'state': state, 'detail': detail, 'checked_at': stamp}

    for tool in tools:
        slug = tool['id']
        old = previous.get(slug)
        if tool['access'] != 'browser' or tool.get('hosting') == 'external':
            record(slug, 'na', 'No first-party browser page.')
        elif not re.fullmatch('[a-z0-9][a-z0-9-]*', slug) or tool['url'] not in (
                '/' + slug + '/', ORIGIN + '/' + slug + '/'):
            record(slug, 'unknown', 'Catalogue address outside the approved tool routes.')
        elif not fresh and reusable(old, now):
            results[slug] = {key: old[key] for key in ('state', 'detail', 'checked_at')}
        else:
            due.append(slug)
    # A slow run leaves explicit gaps. Put those first next time, even on a manual run.
    def priority(slug):
        old = previous.get(slug)
        return 0 if not isinstance(old, dict) or old.get('detail') == NO_SAMPLE else 1

    due.sort(key=priority)
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for slug, result in zip(due, pool.map(lambda slug: check(slug, deadline), due)):
            record(slug, *result)
    return results
