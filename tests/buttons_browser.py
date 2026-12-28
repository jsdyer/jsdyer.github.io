"""Check real image selection, motion preferences and copied button HTML."""


def check_buttons(browser, base):
    context = browser.new_context(device_scale_factor=2, reduced_motion="no-preference")
    try:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base + "/link/")
        gallery = page.locator("#gallery")
        snippet = page.locator("#snippet")

        def image_url(selector):
            return page.locator(selector).evaluate("async img => { await img.decode(); return img.currentSrc }")

        assert gallery.locator("button[data-gif]").count() >= 8
        assert page.locator("#play").is_checked()
        assert image_url('#gallery [data-slug="work"] img').endswith('work.gif')
        assert gallery.locator("img").evaluate_all("""async images => {
            await Promise.all(images.map(img => img.decode()))
            return images.every(img => img.width === 88 && img.height === 31 &&
                img.currentSrc.endsWith(img.closest('[data-gif]') ? '.gif' : '@2x.png') && getComputedStyle(img).imageRendering !== 'pixelated')
        }""")
        assert 'srcset="https://coolcode.ca/link/buttons/aurora@2x.png 2x"' in snippet.input_value()
        assert page.locator("#gif").is_visible()
        assert 'buttons/aurora.gif' in snippet.input_value()
        orbit = '#gallery [data-slug="orbit"]'
        assert image_url(orbit + " img").endswith("orbit.gif")
        page.locator(orbit).click()
        assert image_url("#sample").endswith("orbit.gif")
        assert image_url("#large").endswith("orbit@2x.png")
        assert page.locator("#gif").is_visible()
        assert "prefers-reduced-motion: no-preference" in snippet.input_value()
        original = snippet.input_value()
        page.locator("#play").uncheck()
        assert image_url(orbit + " img").endswith("orbit@2x.png")
        assert image_url("#sample").endswith("orbit@2x.png")
        assert snippet.input_value() == original
        page.locator("#play").check()
        assert image_url("#sample").endswith("orbit.gif")
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("!document.querySelector('#play').checked")
        assert image_url(orbit + " img").endswith("orbit@2x.png")
        assert image_url("#sample").endswith("orbit@2x.png")
        page.locator("#local").check()
        assert 'src="orbit@2x.png"' in snippet.input_value()
        assert 'srcset="orbit.gif"' in snippet.input_value()
        assert 'width="88" height="31"' in snippet.input_value()
        assert 'href="https://coolcode.ca/planetpapers/"' in snippet.input_value()
        page.locator("#motion").uncheck()
        assert "orbit.gif" not in snippet.input_value()
        with page.expect_download() as download:
            page.locator("#retina").click()
        assert download.value.suggested_filename == "orbit@2x.png"
        # Tool-specific embeds, destination links and share URLs stay in sync.
        page.locator("#groups").get_by_role("button", name="Places & history").click()
        page.locator("#animated-only").check()
        assert gallery.locator("button:visible").count() > 0
        assert gallery.locator("button:visible").evaluate_all("""buttons =>
            buttons.every(b => b.dataset.group === 'Places & history' && b.hasAttribute('data-gif'))""")
        page.locator("#animated-only").uncheck()
        halifax = gallery.locator('[data-slug="halifaxtimelens"]')
        halifax.focus()
        page.keyboard.press("End")
        assert page.evaluate("document.activeElement === [...document.querySelectorAll('#gallery button:not([hidden])')].at(-1)")
        halifax.press("Enter")
        assert page.evaluate("document.activeElement.id") == "chosen"
        assert page.url.endswith("#button-halifaxtimelens")
        page.evaluate("""Object.defineProperty(navigator, 'clipboard', {
            configurable:true, value:{writeText: async text => {window.copied=text;}}
        })""")
        page.locator("#permalink").click()
        assert page.evaluate("window.copied") == page.url
        target = "https://coolcode.ca/halifaxtimelens/"
        assert page.locator("#visit").get_attribute("href") == target
        assert target in snippet.input_value() and target in page.locator("#text-link").inner_text()
        page.goto(base + "/link/#button-planetpapers")
        assert page.locator("#visit").get_attribute("href") == "https://coolcode.ca/planetpapers/"
        page.go_back()
        page.wait_for_selector('#gallery [data-slug="halifaxtimelens"][aria-pressed=true]')
        page.locator("#groups").get_by_role("button", name="All", exact=True).click()
        page.set_viewport_size({"width": 320, "height": 720})
        page.locator('#gallery [data-slug="coffee"]').click()
        assert page.evaluate("document.activeElement.id") == "chosen"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#back").click()
        assert page.evaluate("document.activeElement.dataset.slug") == "coffee"
        page.goto(base + "/link/?mode=classic#button-planetpapers")
        assert page.locator("#visit").get_attribute("href") == "https://coolcode.ca/planetpapers/"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert 0 <= page.locator("#chosen").bounding_box()["y"] < 150
        page.locator("#groups").get_by_role("button", name="Small web").click()
        small = gallery.locator("button:visible")
        assert small.count() >= 12
        assert small.evaluate_all("buttons => buttons.every(b => b.dataset.target === 'https://coolcode.ca/')")
        page.locator("#animated-only").check()
        assert small.count() >= 6
        gallery.locator('[data-slug="send-curiosity"]').click()
        assert image_url("#sample").endswith("send-curiosity@2x.png")
        assert "send-curiosity.gif" in snippet.input_value()
        page.reload()
        page.wait_for_selector("#play")
        assert not page.locator("#play").is_checked()
        assert image_url(orbit + " img").endswith("orbit@2x.png")
        page.goto(base + "/link/#button-work")
        page.wait_for_selector('#gallery [data-slug="work"][aria-pressed=true]')
        assert "work.gif" in snippet.input_value()
        assert image_url("#sample").endswith("work@2x.png")
        # Copy only catalogue URLs, even when the referring tool had private inputs.
        page.evaluate("Object.defineProperty(navigator, 'clipboard', {configurable:true,value:{writeText:async s=>window.copied=s}})")
        page.goto(base + "/link/#tool=obsiledger")
        page.wait_for_function("document.querySelector('#link-target').value==='/obsiledger/'")
        page.locator('[data-copy="badge"]').click()
        code = page.evaluate('window.copied')
        assert 'href="https://coolcode.ca/obsiledger/"' in code and 'width="88" height="31"' in code
        assert 'buttons/aurora.png' in code and 'buttons/aurora@2x.png 2x' in code
        assert '<picture><source media="(prefers-reduced-motion: no-preference)"' in code
        assert 'buttons/aurora.gif' in code and ' · Northern lights' in code
        page.select_option('#link-target','/businessbench/')
        page.locator('[data-copy="url"]').click()
        assert page.evaluate('window.copied')=='https://coolcode.ca/businessbench/'
        page.goto(base + "/link/#tool=businesssurvival")
        page.wait_for_function("document.querySelector('#link-target').value==='/businessbench/businesssurvival/'")
        page.locator('[data-copy="url"]').click()
        assert page.evaluate('window.copied')=='https://coolcode.ca/businessbench/businesssurvival/'
        page.goto(base + "/link/#tool=unknown%3Fprivate")
        page.wait_for_function("document.querySelector('#link-target').value==='/'")
        page.evaluate("Object.defineProperty(navigator, 'clipboard', {value:undefined})")
        page.locator('[data-copy="text"]').click()
        assert page.locator('#bookmark textarea').input_value()=='<a href="https://coolcode.ca/">CoolCode.ca</a>'
        assert not errors, errors
    finally:
        context.close()
