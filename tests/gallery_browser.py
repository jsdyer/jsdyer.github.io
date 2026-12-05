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
        assert total >= 87
        featured = page.locator('[aria-labelledby="start"] a.instrument').evaluate_all(
            'links => links.map(link => link.href)')
        preview = browser.new_page(viewport=dict(width=width, height=800))
        requests = []
        preview.on('request', lambda r: requests.append(r.url) if 'gallery-picks.' in r.url else None)
        preview.goto(url + ('/v2/' if width == 320 else '/v2/orbit/'))
        controls = preview.locator('.figure-controls')
        button = controls.locator('button')
        button.wait_for()
        links = preview.locator('.recent-figures a')
        assert links.evaluate_all('links => links.map(link => link.href)') == featured
        assert not requests
        preview.route('**/gallery-picks.*.json', lambda route: route.fulfill(status=503), times=1)
        button.press('Enter')
        controls.get_by_text('Try again', exact=False).wait_for()
        assert links.evaluate_all('links => links.map(link => link.href)') == featured
        button.press('Enter')
        preview.wait_for_function("!document.querySelector('[data-gallery]').hasAttribute('aria-busy')")
        changed = links.evaluate_all('links => links.map(link => link.href)')
        assert len(set(changed)) == 3 and not set(changed).intersection(featured)
        for image in links.locator('img').all():
            image.scroll_into_view_if_needed()
            image.evaluate('img => img.decode()')
        button.press('Enter')
        assert len(requests) == 2
        assert preview.evaluate('document.documentElement.scrollWidth <= innerWidth')
        preview.close()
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
