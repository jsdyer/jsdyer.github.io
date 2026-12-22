"""Verify the year-round homepage, workshop and dated Christmas advice."""
from struct import unpack


def check_christmas(browser, base):
    guide = '/topics/christmas-in-canada/'
    page = browser.new_page(timezone_id='America/Vancouver')
    try:
        page.clock.set_fixed_time('2026-12-05T02:00:00Z')
        for path, width in [('/v1/', 1250), ('/', 320), ('/orbit/', 320)]:
            page.set_viewport_size(dict(width=width, height=850))
            page.goto(base + path, wait_until='domcontentloaded')
            strip = page.locator('[data-holiday-strip]')
            strip.wait_for()
            assert '21 days until Christmas' in strip.text_content()
            assert strip.locator('h2 a').get_attribute('href') == '/topics/holiday-workshop/#christmas'
            assert strip.locator(f'a[href="{guide}"]').is_visible()
            assert strip.locator('[data-h-next]').get_attribute('href').endswith('#boxing-day')
            assert strip.locator('a[href="/strikewatch/porter-airlines/"]').is_visible()
            assert strip.evaluate('e => e.scrollWidth <= e.clientWidth')
            page.goto(base + guide)
            assert page.locator('[data-mail-year]').is_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            for service in ["porter-airlines", "canada-post"]:
                assert page.locator(f'a[href="/strikewatch/{service}/"]').first.is_visible()
            for link in ['/parcelbench/christmas/', '/maplelabel/records/gift-guide/', '#gift-tags']:
                assert page.locator(f'a[href="{link}"]').first.is_visible()
        for date, event in [('2026-12-26', 'boxing-day'), ('2026-12-27', 'new-year'),
                            ('2027-10-31', 'halloween'), ('2027-11-01', 'remembrance'),
                            ('2027-11-12', 'christmas')]:
            page.clock.set_fixed_time(date + 'T17:00:00Z')
            page.goto(base + '/', wait_until='load')
            assert strip.is_visible() and strip.get_attribute('data-event') == event
            assert strip.locator('[data-h-primary]').get_attribute('href') == '/topics/holiday-workshop/#' + event
            assert strip.locator('[data-h-guide]').is_visible() == (event == 'christmas')
            assert strip.locator('[data-h-porter]').is_hidden()
            page.goto(base + guide)
            assert page.locator('[data-mail-year]').is_hidden()
            assert page.locator('.mail a').first.is_visible()
        # An open tab should change at local midnight even without a reload.
        page.clock.set_fixed_time('2026-12-26T07:59:59Z')
        page.goto(base + '/')
        assert strip.locator('[data-h-clock]').text_content() == 'Merry Christmas!'
        page.clock.set_fixed_time('2026-12-26T08:00:00Z')
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        assert strip.get_attribute('data-event') == 'boxing-day'
        check_workshop(page, base)
    finally:
        page.close()


def check_workshop(page, base):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.clock.set_fixed_time('2026-12-22T13:00:00Z')
    page.goto(base + '/topics/holiday-workshop/')
    assert page.locator('#dates a').count() == 18
    assert page.locator('#countdown').text_content() == '3 days until Christmas'

    def choose(event):
        page.select_option('#pick', event)
        assert page.locator(f'#bench > [data-activity="{event}"]').is_visible()
        assert page.url.endswith('#' + event)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), event

    # Edited content should stay local and survive a trip to the next activity.
    choose('christmas')
    page.fill('input[name=note]', 'From a friend')
    page.click('[data-switch="0"]')
    assert page.get_attribute('[data-switch="0"]', 'aria-pressed') == 'false'
    with page.expect_download() as file:
        page.click('[data-save]')
    assert file.value.suggested_filename == 'CoolCode-christmas.png'
    with file.value.path().open('rb') as png:
        head = png.read(24)
        assert head.startswith(b'\x89PNG') and unpack('>II', head[16:24]) == (1800, 1200)
    page.emulate_media(media='print')
    assert page.locator('canvas').is_visible() and page.locator('.controls').is_hidden()
    page.emulate_media(media='screen')
    page.click('#next')
    assert page.url.endswith('#boxing-day')
    page.click('#prev')
    assert page.input_value('input[name=note]') == 'From a friend'
    assert page.url.endswith('/holiday-workshop/#christmas')

    choose('boxing-day')
    assert 'Store B costs $5.20 less' in page.inner_text('.answer')
    page.fill('[name=extra]', '50')
    assert 'Store A costs $20.00 less' in page.inner_text('.answer')
    choose('new-year')
    assert page.locator('.zone.arrived').count() == 1
    page.fill('[name=replay]', '360')
    assert page.locator('.zone.arrived').count() == 6
    choose('valentine')
    page.fill('[name=people]', 'Avery\nJordan')
    assert page.locator('.valentines article').count() == 6
    assert 'Jordan' in page.inner_text('.valentines')
    choose('february')
    for i in range(4):
        page.locator('.bingo button').nth(i).click()
    assert 'Bingo!' in page.inner_text('.answer')
    choose('clover')
    page.click('.patch button[aria-label*="4 leaves"]')
    assert page.locator('.lucky').count() == 1
    choose('easter')
    page.fill('[name=places]', 'Kitchen | Plates\nDesk | Paper')
    assert page.locator('.trail article').count() == 2
    assert 'Kitchen' not in page.inner_text('.trail')
    choose('earth')
    page.fill('[name=distance]', '10')
    assert '96 L' in page.inner_text('.output')
    choose('mothers-day')
    page.fill('[name=count]', '19')
    assert page.locator('canvas').is_visible()
    choose('victoria')
    page.select_option('[name=b]', '44.65')
    assert 'Equal daylight' in page.inner_text('.answer')
    choose('fathers-day')
    page.fill('[name=words]', 'Orchard, Trails, Bicycles')
    page.click('[data-build]')
    page.click('[data-solve]')
    assert 'BICYCLES' in page.inner_text('.puzzle.solved').upper()
    choose('canada')
    page.click('[data-add]')
    page.click('[data-undo]')
    assert page.locator('canvas').is_visible()
    choose('august')
    page.fill('[name=people]', '13')
    assert '26 hot dogs' in page.inner_text('.answer')
    choose('labour')
    page.fill('[name=commutes]', '6')
    assert 'within your workweek' in page.inner_text('.answer')
    choose('reconciliation')
    page.fill('[name=learned]', 'A reflection')
    assert 'A reflection' in page.inner_text('.learned')
    choose('thanksgiving')
    assert '14:45' in page.inner_text('.answer')
    page.fill('[name=serve]', '01:00')
    assert '21:45 · previous day' in page.inner_text('.answer')
    choose('halloween')
    page.select_option('[name=stencil]', '1')
    assert page.locator('canvas').is_visible()
    choose('remembrance')
    page.click('[data-start]')
    assert page.locator('[data-start]').is_disabled()
    page.click('[data-clear]')
    assert page.locator('[data-start]').is_enabled()
    assert not errors, errors
