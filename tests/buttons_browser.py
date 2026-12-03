"""Check real image selection, motion preferences and copied button HTML."""


def check_buttons(browser, base):
    context = browser.new_context(device_scale_factor=2, reduced_motion="no-preference")
    try:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base + "/v2/link/")
        gallery = page.locator("#gallery")
        snippet = page.locator("#snippet")

        def image_url(selector):
            return page.locator(selector).evaluate("async img => { await img.decode(); return img.currentSrc }")

        assert gallery.locator("button[data-gif]").count() >= 8
        assert gallery.locator("img").evaluate_all("""async images => {
            await Promise.all(images.map(img => img.decode()))
            return images.every(img => img.width === 88 && img.height === 31 &&
                img.currentSrc.endsWith('@2x.png') && getComputedStyle(img).imageRendering !== 'pixelated')
        }""")
        assert 'srcset="https://coolcode.ca/v2/link/buttons/canada@2x.png 2x"' in snippet.input_value()
        assert page.locator("#gif").is_hidden()
        orbit = '#gallery [data-slug="orbit"]'
        page.locator("#play").check()
        assert image_url(orbit + " img").endswith("orbit.gif")
        page.locator(orbit).click()
        assert image_url("#sample").endswith("orbit.gif")
        assert image_url("#large").endswith("orbit@2x.png")
        assert page.locator("#gif").is_visible()
        assert "prefers-reduced-motion: no-preference" in snippet.input_value()
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("!document.querySelector('#play').checked")
        assert image_url(orbit + " img").endswith("orbit@2x.png")
        assert image_url("#sample").endswith("orbit@2x.png")
        page.locator("#local").check()
        assert 'src="orbit@2x.png"' in snippet.input_value()
        assert 'srcset="orbit.gif"' in snippet.input_value()
        assert 'width="88" height="31"' in snippet.input_value()
        assert 'href="https://coolcode.ca/"' in snippet.input_value()
        page.locator("#motion").uncheck()
        assert "orbit.gif" not in snippet.input_value()
        with page.expect_download() as download:
            page.locator("#retina").click()
        assert download.value.suggested_filename == "orbit@2x.png"
        page.set_viewport_size({"width": 320, "height": 720})
        page.locator('#gallery [data-slug="coffee"]').click()
        assert page.evaluate("document.activeElement.id") == "chosen"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
    finally:
        context.close()
