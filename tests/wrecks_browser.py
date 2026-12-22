"""Exercise the dated Nova Scotia shipwreck chart."""


def check_wrecks(browser, base):
    page = browser.new_page(viewport=dict(width=720, height=850))
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + '/winterroads/')
        page.select_option('#visual-choice', 'wrecks')
        page.locator('#wr-live').wait_for()
        assert '45 of 54' in page.inner_text('#wr-coverage')
        assert page.inner_text('#wr-name') == 'Napier'
        assert page.get_attribute('#wr-record', 'href').endswith('#wreck=1eefe593902b0de9')
        page.click('#wr-next')
        assert page.get_attribute('#wr-pin', 'visibility') == 'hidden'
        page.select_option('#wr-vessel', label="Ellen · off chart")
        assert 'outside' in page.inner_text('#wr-position')
        group = page.locator('#wr-marks g:has(text)').first
        group.click()
        first = page.input_value('#wr-vessel')
        group.click()
        assert page.input_value('#wr-vessel') != first
        assert page.get_attribute('#wr-pin', 'visibility') == 'visible'
        page.select_option('#wreck-day', '1917-12-06')
        assert page.locator('#wr-vessel option').count() == 9
        page.click('#wr-prev')
        assert '9 of 9' in page.inner_text('#wr-number')
        page.select_option('#visual-choice', 'winterroads')
        assert page.locator('label[for="wr-day"]').evaluate('e => e.control.type') == 'range'
        assert page.locator('#wr-day').count() == page.locator('#wr-data').count() == 1
        page.goto(base + '/wrecks/')
        page.select_option('#visual-choice', 'winterroads')
        page.select_option('#visual-choice', 'wrecks')
        assert page.input_value('#wreck-day') != '1917-12-06'
        page.locator('#wr-live').wait_for()
        for width in (320, 720, 1150):
            page.set_viewport_size(dict(width=width, height=850))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
    finally:
        page.close()
    page = browser.new_page(java_script_enabled=False)
    try:
        page.goto(base + '/wrecks/')
        assert 'Napier' in page.locator('#wr-static:visible').inner_text()
    finally:
        page.close()
