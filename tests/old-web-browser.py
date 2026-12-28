"""After building, verify the explorer without sending page views or search terms."""
from pathlib import Path
import os
from functools import lru_cache
from urllib.request import urlopen
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1] / 'dist'
URL = 'https://coolcode.ca/topics/what-happened-to-old-websites/'


@lru_cache(maxsize=25)
def index(relative):
    mirror = os.getenv("OLD_WEB_INDEX_DIR")
    if mirror:
        return (Path(mirror) / relative).read_bytes()
    with urlopen('https://coolcode.ca/' + relative, timeout=15) as response:
        return response.read()


def local(route):
    target = urlsplit(route.request.url)
    relative = target.path.strip('/') + ('/index.html' if target.path.endswith('/') else '')
    path = ROOT / relative
    if target.hostname == 'coolcode.ca' and ROOT in path.resolve().parents and path.is_file():
        return route.fulfill(path=path)
    if (target.hostname == 'coolcode.ca' and target.path.endswith('.json')
            and target.path.count('/') in (2, 3, 4) and not target.query
            and not target.path.startswith(('/api/', '/assets/'))):
        if '..' in Path(relative).parts:
            return route.abort()
        return route.fulfill(body=index(relative), content_type='application/json')
    return route.fulfill(body='{}', content_type='application/json')


def verify(browser, width):
    page = browser.new_page(viewport={'width': width, 'height': 830})
    page.set_default_timeout(35000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/*', local)
    page.goto(URL)
    page.locator('#term').wait_for()
    assert page.evaluate("""[...document.querySelectorAll('#search input, #search select, #search button')]
        .every(node => { const r=node.getBoundingClientRect()
          return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===node })""")
    for fragment, expected in [('c=bytes&q=0x80', 'windows-1252'), ('c=modules', 'Protracker'),
                               ('c=neighbourhoods&q=Fortress', 'TimesSquare'),
                               ('c=emoji&q=%E2%9D%A4%EF%B8%8F', 'F991'), ('c=ansi&year=1996', '0196ciph')]:
        page.goto(URL+'#'+fragment)
        expect(page.locator('#hits')).to_contain_text(expected, timeout=12000)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for key, term, parent in [
        ('mailhistory', 'Gmail', 'webhistory'),
        ('directorydays', 'Brantford', 'webhistory'),
        ('tldtimeline', 'shaw', 'domainalmanac'),
        ('stillplayable', 'Halo', 'internetgraveyard'),
        ('streaminghistory', 'Spotify', 'formatshift'),
        ('usenetatlas', 'comp.org.fidonet', 'bbsatlas'),
        ('skinparade', 'Netscape', 'sharewareshelf'),
    ]:
        page.goto(URL + f'#c={key}&q={term}')
        expect(page.locator(f'#hits a[href^="/{parent}/{key}/#"]').first).to_be_visible(timeout=12000)
    page.click('#reset')
    page.select_option('#caStart', '2002')
    page.click('#caOpen button')
    expect(page.locator('.ca-lead')).to_contain_text('$44.95')
    page.select_option('#caSeries', 'dial-up-2001')
    page.select_option('#caVs', '2001')
    expect(page.locator('.ca-figure')).to_contain_text('46.1%')
    page.select_option('#caPlace', 'citylangleybc')
    page.reload()
    expect(page.locator('#caPlace')).to_have_value('citylangleybc')
    page.select_option('#caYear', '1993')
    expect(page.locator('#caContent')).to_contain_text('8 matching entries')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.goto(URL+'#canada=1948')
    expect(page.locator('.ca-lead')).to_contain_text('DATAR')
    expect(page.locator('#caPrev')).to_be_disabled()
    page.fill('#term', 'GeoCities')
    page.press('#term', 'Enter')
    page.locator('#progress').wait_for(state='hidden')
    expect(page.locator('#failures')).to_be_hidden()
    expect(page.locator('#hits')).to_contain_text('1999-05-28', timeout=35000)
    expect(page.locator('#hits')).to_contain_text('2009-10-26')
    page.locator('#hits button').first.click()
    with page.expect_download() as event:
        page.click('#export')
    assert 'geocities' in event.value.path().read_text().lower()
    page.fill('#filter', 'floppy')
    assert 0 < page.locator('#questions section:visible').count() < page.locator('#questions section').count()
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        for width in (320, 390, 768, 1280):
            verify(browser, width)
        browser.close()
