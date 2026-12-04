"""Exercise the gallery on a phone, on desktop and without scripting."""


def check_gallery(browser, url):
    path = url + '/topics/visual-data-tools/'
    for width in (320, 1280):
        page = browser.new_page(viewport=dict(width=width, height=800))
        page.goto(url + '/topics/')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('a[href="/topics/visual-data-tools/"]').first.click()
        page.wait_for_selector('#filters')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        cards = page.locator('.instruments article:visible')
        total = cards.count()
        assert total >= 50
        page.fill('#query', 'SÉCHELT')
        page.select_option('#group', 'sky')
        page.select_option('#kind', 'compare')
        page.reload()
        page.wait_for_selector('#filters')
        assert cards.count() == 1
        page.select_option('#kind', 'time')
        assert not cards.count() and page.is_disabled('#random')
        page.click('#clear')
        assert cards.count() == total and page.url == path
        page.fill('#query', 'Sechelt')
        page.route('**/quakeecho/**', lambda route: route.fulfill(body='Example'))
        page.click('#random')
        page.wait_for_url('**/quakeecho/?area=Sechelt#shaking')
        page.go_back()
        page.wait_for_selector('#filters')
        assert cards.count() == 1
        page.close()
    page = browser.new_page(java_script_enabled=False)
    page.goto(path)
    assert page.is_hidden('#filters')
    assert page.locator('a.instrument:visible').count() == total
    page.close()
