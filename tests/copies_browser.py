"""Check the V2 comparison on direct visits and when opened from the desk."""


def check_copies(browser, url):
    for width in (320, 1200):
        page = browser.new_page(viewport=dict(width=width, height=850))
        page.goto(url + ('/v2/' if width == 320 else '/v2/copies/'))
        if width == 320:
            page.click('.new-exhibits a[href="/v2/copies/"]')
            assert page.url.endswith('/v2/copies/')
        page.wait_for_selector('#cp-years button')
        assert '1,000 requests' in page.inner_text('#cp-bars')
        assert 'February · 999' in page.inner_text('#cp-detail')
        assert page.locator('#cp-detail a').first.get_attribute('href') == '/atippopularity/#from=2025-02&to=2025-02'
        page.click('#cp-compare [data-measure=months]')
        assert '26 months' in page.inner_text('#cp-bars')
        page.click('#cp-compare [data-measure=peak]')
        assert 'December 2021' in page.inner_text('#cp-result')
        page.click('#cp-years button[value="2019"]')
        assert 'missing' in page.inner_text('#cp-detail')
        page.click('#cp-years button[value="2021"]')
        assert 'December · 4' in page.inner_text('#cp-detail')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        cards = page.locator('.recent-figures a')
        assert cards.count() == 3
        for image in cards.locator('img').all():
            image.scroll_into_view_if_needed()
            image.evaluate('img => img.decode()')
        page.close()
    page = browser.new_page(java_script_enabled=False)
    page.goto(url + '/v2/copies/')
    assert page.is_visible('#cp-fallback') and not page.is_visible('#cp-compare')
    page.close()
