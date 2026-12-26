"""Play a full evening against built files. No network, analytics or remote calls."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(os.getenv('OLD_WEB_DIST', Path(__file__).resolve().parents[1] / 'dist')).resolve()
URL = 'https://coolcode.ca/topics/what-happened-to-old-websites/'


def local(route):
    url = urlsplit(route.request.url)
    path = ROOT / url.path.lstrip('/')
    if url.path.endswith('/'):
        path /= 'index.html'
    if url.hostname == 'coolcode.ca' and ROOT in path.resolve().parents and path.is_file():
        return route.fulfill(path=path)
    return route.fulfill(body='{}', content_type='application/json')


def verify(browser, width):
    page = browser.new_page(viewport={'width': width, 'height': 840}, accept_downloads=True)
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/*', local)

    def fits():
        assert not errors, errors
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (page.url, width)
        assert page.evaluate('evConsole.scrollWidth <= evConsole.clientWidth + 1'), (page.url, width)

    def step(i):
        page.click(f'#evTabs [data-step="{i}"]')
        fits()

    def button(label):
        return page.get_by_role('button', name=label, exact=True)

    page.goto(URL)
    page.click('#evEntry .ev-start-main')
    expect(page.locator('#evRate')).to_have_value('56')
    expect(page.locator('#evDate')).to_contain_text('Toronto, ON')
    assert page.locator('#evYear option').count() == 43
    if width <= 650:
        page.click('#evJump')
    page.select_option('#evPace', '1')
    page.check('#evSound')
    page.click('#evConnect')
    expect(page.locator('#evConnect')).to_be_disabled()
    expect(page.locator('.ev-mail')).to_have_count(3, timeout=10000)
    page.locator('.ev-mail').first.click()
    page.locator('#evContent .ev-box button').first.click()
    expect(page.locator('#evContent')).to_contain_text('Your local reply')
    step(2)
    assert page.locator('#evDest option').count() >= 8
    page.locator('#evContent .ev-primary').first.click()
    expect(page.locator('.ev-answer')).to_be_visible()
    step(3)
    page.locator('#evContent .ev-controls button').first.click()
    expect(page.locator('.ev-chat')).to_contain_text('You >')
    step(4)
    expect(page.locator('#evContent')).to_contain_text('5 min 26 s')
    page.locator('#evContent .ev-box .ev-primary').first.click()
    button('Let them call').click()
    expect(page.locator('#evOnline')).to_have_text('Line free')
    expect(page.locator('#evFinish')).to_be_disabled()
    expect(page.locator('#evTaskTitle')).to_have_text('Transfer paused')
    page.click('#evConnect')
    button('Pause').click()
    expect(page.locator('#evFinish')).to_be_disabled()
    button('Resume').click()
    page.click('#evFinish')
    expect(page.locator('#evContent audio')).to_be_visible()
    expect(page.locator('#evRemain')).to_have_text('2,048,921 bytes')
    step(5)
    button('Sign off').click()
    expect(page.locator('#evContent')).to_contain_text('Good night, Toronto')
    with page.expect_download() as event:
        button('Save evening log').click()
    log = event.value.path().read_text(encoding='utf-8')
    assert log.count('Received Aurora Loop.mp3') == 1 and 'Freed the line' in log
    assert '2,048,921 bytes received' in log
    fits()

    page.goto(URL + '#evening=1999&city=citytorontoon&line=960')
    expect(page.locator('#evRate')).to_have_value('960')
    page.click('#evConnect')
    expect(page.locator('.ev-mail')).to_have_count(3)
    step(4)
    expect(page.locator('#evContent')).to_contain_text('19 s at 960 kbps')
    page.locator('#evContent .ev-box .ev-primary').first.click()
    expect(page.locator('#evCall')).to_be_empty()
    step(1)
    page.locator('.ev-mail').first.click()
    expect(page.locator('#evTaskTitle')).to_have_text('Transfer complete')
    page.click('#evChange')
    page.click('#evRestart')
    expect(page.locator('#evOnline')).to_have_text('Offline')

    for year, place in [(1999, 'cityhalifaxns'), (1993, 'citylangleybc'), (1984, 'citywillowdaleon')]:
        page.goto(f'{URL}#evening={year}&city={place}')
        expect(page.locator('#evCity')).to_have_value(place)
        expect(page.locator('#evYear')).to_have_value(str(year))
        fits()
    page.click('#evConnect')
    expect(page.locator('.ev-mail')).to_have_count(3, timeout=10000)
    step(2)
    expect(page.locator('#evDest')).to_be_visible()
    step(4)
    expect(page.locator('#evContent')).not_to_contain_text('MP3')
    page.locator('#evContent .ev-box .ev-primary').first.click()
    if page.is_visible('#evFinish'):
        page.click('#evFinish')
    with page.expect_download() as event:
        page.locator('#evContent [download]').click()
    assert b'Willowdale' in event.value.path().read_bytes()
    for year in (2004, 2015, 2019, 2026):
        page.goto(f'{URL}#evening={year}')
        expect(page.locator('#evYear')).to_have_value(str(year))
        expect(page.locator('#evConnect')).to_be_visible()
        fits()
    page.fill('#evFind', 'NoMatchesHere')
    expect(page.locator('#evConsole')).to_be_hidden()
    page.fill('#evFind', 'Halifax')
    expect(page.locator('#evConsole')).to_be_visible()
    page.goto(URL + '#evening=1904')
    expect(page.locator('#evLoading')).to_contain_text('Choose a recorded year')
    page.goto(URL + '#canada=1999')
    expect(page.locator('#caEvening')).to_be_visible()
    page.click('#caEvening')
    expect(page.locator('#evYear')).to_have_value('1999')
    fits()
    page.close()
    print('Passed evening at', width, flush=True)


if __name__ == '__main__':
    with sync_playwright() as pl:
        browser = pl.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        for width in (320, 390, 768, 1280):
            verify(browser, width)
        browser.close()
