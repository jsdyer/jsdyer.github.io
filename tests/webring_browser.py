"""Exercise the unlisted ring, sample badge and ordinary directory links."""
from urllib.parse import urlsplit, urljoin
import re


def check_webring(browser, base):
    url = base + '/v2/webring/'
    page = browser.new_page(viewport={"width": 320, "height": 790})
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    try:
        page.goto(url)
        assert 'noindex' in page.locator('meta[name="robots"]').get_attribute('content')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        ids = page.locator('#list li').evaluate_all('(items) => items.map(item => item.dataset.id)')
        assert len(ids) == len(set(ids)) >= 2
        assert page.locator('#nodes button').count() == len(ids)
        for i, key in enumerate(ids):
            assert page.locator('#visit').get_attribute('href') == base + '/' + key + '/'
            assert page.locator('#nodes [aria-current=true]').inner_text() == f'{i+1:02}'
            page.locator('#next').click()
        assert page.url == url + '#stop/' + ids[0]
        page.locator('#prev').click()
        assert page.url == url + '#stop/' + ids[-1]
        page.locator('#random').click()
        assert not page.url.endswith('/' + ids[-1])
        page.go_back()
        assert page.locator('#visit').get_attribute('href') == base + '/' + ids[-1] + '/'
        page.locator('#list button').nth(1).click()
        assert page.url == url + '#stop/' + ids[1]
        page.locator('#origin').select_option(ids[0])
        names = page.locator('#list h3 a').all_inner_texts()
        assert page.locator('#neighbours').inner_text() == (
            f'From {names[0]}, Prev leads to {names[-1]} and Next leads to {names[1]}.')
        code = page.locator('#code').input_value()
        leaf = page.locator('#ring-leaf path').get_attribute('d')
        assert page.locator('#sample svg path').get_attribute('d') == leaf
        assert leaf in code and '<image' not in code and '<img' not in code
        links = re.findall('href="([^"]+)"', code)
        assert len(links) == 4 and all(link.startswith('https://coolcode.ca/v2/webring/') for link in links)
        assert '<script' not in code and 'Demo' in code
        page.evaluate("""Object.defineProperty(navigator, 'clipboard', {
            configurable:true, value:{writeText: async text => {window.copiedBadge=text;}}
        })""")
        page.locator('#copy').click()
        assert page.evaluate('window.copiedBadge') == code
        page.locator('#sample a').last.click()
        page.wait_for_url(url + '#stop/' + ids[1])
        page.goto(url + '#' + urlsplit(links[1]).fragment)
        page.wait_for_url(url + '#stop/' + ids[-1])
        assert page.locator('#visit').get_attribute('href') == base + '/' + ids[-1] + '/'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
    finally:
        page.close()

    static = browser.new_page(java_script_enabled=False)
    try:
        static.goto(url)
        assert static.locator('#list h3 a').count() == len(ids)
        directory = static.locator('.wander a').evaluate_all('(items) => items.map(item => item.href)')
        static.goto(urljoin(base, '/directory/'))
        for link in directory:
            assert static.locator('#' + urlsplit(link).fragment).count() == 1
    finally:
        static.close()
