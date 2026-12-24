"""Exercise the gallery on a phone, on desktop and without scripting."""


from browser_images import check_image


def check_gallery(browser, url):
    path = url + '/topics/visual-data-tools/'
    for width in (320, 1280):
        page = browser.new_page(viewport=dict(width=width, height=800))
        page.goto(url + '/topics/')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        query = page.locator('#topic-query')
        query.fill('nicomekl')
        assert page.locator('a[href="/topics/rivers-and-meltwater/"]').is_visible()
        query.fill('River Pulse')
        assert page.locator('a[href="/topics/rivers-and-meltwater/"]').is_visible()
        query.fill('unmatched-123456789')
        assert 'No matches' in page.inner_text('#topic-total')
        page.click('#topic-clear')
        assert query.input_value() == '' and page.evaluate('document.documentElement.scrollWidth <= innerWidth')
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
        preview.goto(url + ('/' if width == 320 else '/orbit/'))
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
            check_image(image)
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
        page.check('#guided')
        guided_count = cards.count()
        assert 0 < guided_count < total and page.url == path + '?guided=1'
        assert cards.locator('a.guide-link').count() == guided_count
        page.fill('#query', 'Glacier Ledger')
        page.reload()
        page.wait_for_selector('#filters')
        # A project can have several guided comparisons. Each must round-trip
        # to its own worked example and preserve the same filtered results.
        matches = cards.locator('.guide-link').evaluate_all('links => links.map(link => link.hash)')
        assert {'#try-glacierledger', '#try-peyto-summers'} <= set(matches)
        assert page.is_checked('#guided') and cards.count() == len(matches)
        for anchor in ('#try-glacierledger', '#try-peyto-summers'):
            card = cards.filter(has=page.locator(f'a.guide-link[href$="{anchor}"]'))
            preview_url = card.locator('.instrument').get_attribute('href')
            assert preview_url.startswith('/glacierledger/?')
            card.locator('.guide-link').click()
            page.wait_for_url('**/weather-history/' + anchor)
            picture = page.locator(anchor + ' .topic-preview > a')
            assert picture.get_attribute('href') == preview_url
            check_image(picture.locator('img'))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.go_back()
            page.wait_for_selector('#filters')
            assert page.is_checked('#guided') and page.input_value('#query') == 'Glacier Ledger'
            assert cards.locator('.guide-link').evaluate_all('links => links.map(link => link.hash)') == matches
        page.click('#clear')
        assert not page.is_checked('#guided') and cards.count() == total and page.url == path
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
    assert page.locator('.guide-link:visible').count() == guided_count
    page.close()
