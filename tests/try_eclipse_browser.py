"""Play both outcomes, compare the hours and check the printable evidence."""
from playwright.sync_api import expect


def check_eclipse(browser, base):
    url = base.rstrip('/') + '/facts/try/eclipse/'
    page = browser.new_page(viewport={"width": 320, "height": 760}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(url)
        cards = page.locator('#ec-charts button')
        expect(cards).to_have_count(5)
        expect(page.locator('#ec-time')).to_have_text('4 pm EDT')
        expect(page.locator('#ec-scale')).to_contain_text('0–450 MW')
        values = cards.locator('.ec-value').all_text_contents()
        assert sorted(values) == ['255 MW', '342 MW', '383 MW', '419 MW', '80 MW']
        assert all('Apr' not in label for label in cards.locator('.ec-id').all_text_contents())
        eclipse = values.index('80 MW')
        cards.nth(eclipse).press('Enter')
        expect(page.locator('#ec-verdict')).to_be_focused()
        expect(page.locator('#ec-verdict')).to_contain_text('Right!')
        expect(cards).to_have_count(0)
        expect(page.locator('.ec-eclipse .ec-id')).to_contain_text('Apr 8')
        expect(page.locator('#ec-solar-note')).to_contain_text('+151 MW')
        clock = page.locator('#ec-hour')
        clock.press('ArrowRight')
        expect(page.locator('#ec-time')).to_have_text('5 pm EDT')
        expect(page.locator('.ec-eclipse .ec-value')).to_contain_text('231 MW')
        assert sorted(page.locator('.ec-value small').all_text_contents()) == [
            '+151 MW', '-39 MW', '-61 MW', '-72 MW', '-80 MW']
        page.locator('#ec-metric [data-mode="demand"]').click()
        expect(page.locator('#ec-demand-note')).to_contain_text('944 MW')
        expect(page.locator('#ec-solar-note')).to_be_hidden()
        expect(page.locator('#ec-scale')).to_contain_text('13,000–17,000 MW')
        expect(page.locator('.ec-eclipse .ec-value')).to_contain_text('15,219 MW')
        clock.press('ArrowLeft')
        expect(page.locator('.ec-eclipse .ec-value small')).to_have_text('+944 MW')
        clock.press('Home')
        expect(page.locator('#ec-time')).to_have_text('11 am EDT')
        expect(page.locator('.ec-value small')).to_have_count(0)
        clock.press('End')
        expect(page.locator('#ec-time')).to_have_text('8 pm EDT')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.set_viewport_size({"width": 1200, "height": 900})
        page.locator('#ec-replay').click()
        expect(page.locator('#ec-question')).to_be_focused()
        expect(page.locator('#ec-result')).to_be_hidden()
        expect(page.locator('#ec-time')).to_have_text('4 pm EDT')
        expect(page.locator('#ec-metric [data-mode="solar"]')).to_have_attribute('aria-pressed', 'true')
        # The eclipse moves on replay, so the same position is now a miss.
        cards.nth(eclipse).click()
        expect(page.locator('#ec-verdict')).to_contain_text('You picked April')
        expect(page.locator('.ec-eclipse .ec-id')).to_contain_text('Apr 8')
        assert not errors, errors
    finally:
        page.close()

    plain = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 760})
    try:
        plain.goto(url)
        expect(plain.locator('#ec-board')).to_be_hidden()
        plain.locator('#ec-records summary').click()
        expect(plain.locator('#ec-records tbody tr')).to_have_count(5)
        expect(plain.locator('#ec-records tbody tr').nth(1).locator('td')).to_have_text(['80', '231', '+151'])
        assert plain.evaluate('document.documentElement.scrollWidth <= innerWidth')
    finally:
        plain.close()
