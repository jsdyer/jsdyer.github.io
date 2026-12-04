"""Check paper output against the live selection without a PDF parser dependency."""


def check_print(browser, base):
    page = browser.new_page()
    try:
        page.goto(base + "/v2/licences/")
        page.locator("#rg-authority").select_option("cga")
        page.locator('#rg-bars [data-year="2025"]').click()
        page.locator("#directory-query").fill("Halifax")

        # Intercept only the dialog. Check both button scopes, the browser
        # shortcut, and state restoration when the print preview closes.
        page.evaluate("window.print = () => dispatchEvent(new Event('beforeprint'))")
        page.locator('[data-print]:not([data-print="directory"])').first.click()
        page.emulate_media(media="print")
        assert page.locator("#directory").is_hidden()
        assert page.locator(".retro-desk").is_hidden()
        assert "Curaçao" in page.locator("#dd-licences .paper-choice:visible").first.inner_text()
        bars = page.locator("#rg-bars button")
        assert bars.count() > 1 and all(bar.is_visible() for bar in bars.all())
        assert "2025" in page.locator(".paper-years").inner_text()
        assert page.locator("#rg-records").get_attribute("data-paper-url").endswith("#register-year-2025")
        page.evaluate("dispatchEvent(new Event('afterprint'))")
        page.emulate_media(media="screen")
        assert not page.locator("[data-paper-label],[data-paper-url]").count()
        assert page.locator("#rg-authority").input_value() == "cga"

        page.locator('[data-print="directory"]').click()
        page.emulate_media(media="print")
        assert page.locator(".hero").is_hidden()
        assert "Halifax" in page.locator("#directory-results").inner_text()
        assert page.locator("#directory-results a[data-paper-url]").first.is_visible()
        page.evaluate("dispatchEvent(new Event('afterprint'))")
        page.evaluate("dispatchEvent(new Event('beforeprint'))")
        assert page.locator(".hero").is_visible() and page.locator("#directory").is_visible()
        page.evaluate("dispatchEvent(new Event('afterprint'))")
        page.emulate_media(media="screen")
        assert page.locator("#directory-query").input_value() == "Halifax"
        assert page.pdf(format="Letter").startswith(b"%PDF")
        assert not page.locator("[data-paper-label]").count()

        if not page.locator("#discuss-view").count():
            return
        page.goto(base + "/v2/community/")
        page.locator("#join").click()
        draft = page.locator("details[open] textarea").first
        draft.fill("Keep this draft out of the printout")
        assert page.locator("[data-print]").first.is_visible()
        page.emulate_media(media="print")
        assert draft.is_hidden()
        assert page.locator("details[open] summary").first.is_visible()
        assert page.locator("#threads details:not([open]):visible").count() == 0
        assert page.pdf(format="A4").startswith(b"%PDF")
        page.emulate_media(media="screen")
        assert draft.input_value() == "Keep this draft out of the printout"
    finally:
        page.close()
