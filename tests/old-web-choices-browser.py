"""Check selection semantics in a local build. All requests stay inside the test."""
from pathlib import Path
import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(os.getenv('OLD_WEB_DIST', Path(__file__).resolve().parents[1] / 'dist')).resolve()
BASE = 'https://coolcode.ca/topics/what-happened-to-old-websites/'


def local(route):
    url = urlsplit(route.request.url)
    assert route.request.method == 'GET'
    if url.path == '/assets/page-views.js':
        return route.fulfill(content_type='text/javascript', body='''
            window.choices = []
            window.coolcodeOldWebChoice = choice => choices.push(choice)
        ''')
    path = ROOT / url.path.lstrip('/')
    if url.path.endswith('/'):
        path /= 'index.html'
    if url.hostname == 'coolcode.ca' and ROOT in path.resolve().parents and path.is_file():
        return route.fulfill(path=path)
    return route.fulfill(body='{}', content_type='application/json')


def verify(page):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/*', local)
    page.set_default_timeout(10000)

    def check(*events):
        # Wait longer than the input settling period to catch duplicate emissions.
        page.wait_for_timeout(620)
        actual = page.evaluate('choices.splice(0)')
        assert actual == list(events), (actual, events)
        assert not errors, errors

    def visit(target):
        page.goto('about:blank')
        page.goto(BASE + target)

    visit('')
    check()
    page.fill('#term', 'private terms')
    page.select_option('#which', 'emoji')
    page.fill('#when', '1999')
    page.click('#search button')
    check(dict(experience='explorer', open=True, year=1999))
    page.fill('#term', 'other text')
    page.click('#search button')
    check()
    page.click('#reset')
    page.click('#evEntry .ev-start-main')
    expect(page.locator('#evDate')).to_contain_text('Toronto')
    check(dict(experience='evening', open=True, year=1999))
    page.select_option('#evYear', '1998')
    expect(page.locator('#evDate')).to_contain_text('1998')
    check(dict(experience='evening', year=1998))
    page.fill('#evFind', 'Calg')
    expect(page.locator('#evDate')).to_contain_text('Calgary')
    check()
    page.click('#evConnect')
    check(dict(experience='evening', city='citycalgaryab'))
    page.click('#evCanada')
    expect(page.locator('#caPlace')).to_have_value('citycalgaryab')
    check(dict(experience='canada', open=True, year=1998))
    page.select_option('#caPlace', 'area604')
    check()
    page.select_option('#caPlace', 'cityhalifaxns')
    page.select_option('#caPlace', 'citylangleybc')
    check(dict(experience='canada', city='citylangleybc'))
    page.click('#caPrev')
    expect(page.locator('#caYear')).to_have_value('1997')
    check(dict(experience='canada', year=1997))
    visit('#evening=1999&city=cityhalifaxns')
    expect(page.locator('#evDate')).to_contain_text('Halifax')
    check(dict(experience='evening', open=True, year=1999, city='cityhalifaxns'))
    page.select_option('#evCity', 'citytorontoon')
    check(dict(experience='evening', city='citytorontoon'))
    page.select_option('#evCity', 'cityhalifaxns')
    check()
    page.reload()
    expect(page.locator('#evDate')).to_contain_text('Halifax')
    check()
    visit('#evening=1999&city=cityfakebc')
    expect(page.locator('#evHint')).to_contain_text('No matching record')
    check(dict(experience='evening', open=True, year=1999))
    visit('#canada=1993&place=citylangleybc')
    expect(page.locator('#caPlace')).to_have_value('citylangleybc')
    check(dict(experience='canada', open=True, year=1993, city='citylangleybc'))
    page.click('#caEvening')
    expect(page.locator('#evDate')).to_contain_text('Langley')
    check(dict(experience='evening', open=True, year=1993, city='citylangleybc'))
    visit('#canada=3000')
    check()
    print('Old Web choice checks passed')


if __name__ == '__main__':
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        verify(browser.new_page())
        browser.close()
