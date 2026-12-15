"""Verify seasonal placement, dated advice and the permanent guide."""
def check_christmas(browser, base):
    guide = '/topics/christmas-in-canada/'
    page = browser.new_page(timezone_id='America/Vancouver')
    try:
        page.clock.set_fixed_time('2026-12-05T02:00:00Z')
        for path, width in [('/v1/', 1250), ('/', 320), ('/orbit/', 320)]:
            page.set_viewport_size(dict(width=width, height=850))
            page.goto(base + path, wait_until='domcontentloaded')
            strip = page.locator('.cc-yule')
            strip.wait_for()
            assert '21 days until Christmas' in strip.text_content()
            assert strip.locator('h2 a').get_attribute('href') == guide
            assert strip.locator('a[href="/strikewatch/porter-airlines/"]').is_visible()
            assert strip.evaluate('e => e.scrollWidth <= e.clientWidth')
            page.goto(base + guide)
            assert page.locator('[data-mail-year]').is_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            for service in ["porter-airlines", "canada-post"]:
                assert page.locator(f'a[href="/strikewatch/{service}/"]').first.is_visible()
            for link in ['/parcelbench/christmas/', '/maplelabel/records/gift-guide/', '#gift-tags']:
                assert page.locator(f'a[href="{link}"]').first.is_visible()
        for date, visible in [('2026-12-26', False), ('2027-10-31', False), ('2027-11-01', True)]:
            page.clock.set_fixed_time(date + 'T17:00:00Z')
            page.goto(base + '/', wait_until='load')
            assert page.locator('.cc-yule').is_visible() == visible
            page.goto(base + guide)
            assert page.locator('[data-mail-year]').is_hidden()
            assert page.locator('.mail a').first.is_visible()
    finally:
        page.close()
