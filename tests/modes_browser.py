"""Check V2 theme controls, navigation, stored choices and printing."""
from playwright.sync_api import expect


def check_modes(browser, base):
    context = browser.new_context(viewport={"width": 320, "height": 800})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    root = page.locator("html")
    picker = page.get_by_role("group", name="Colour and layout")

    def choose(label):
        button = picker.get_by_role("button", name=label, exact=True)
        button.press("Enter")
        expect(button).to_have_attribute("aria-pressed", "true")
        expect(picker.locator('[aria-pressed="true"]')).to_have_count(1)
        expect(root).to_have_attribute("data-mode", label.lower())
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (label, page.url)

    try:
        page.goto(base + "/v2/")
        expect(root).to_have_attribute("data-mode", "light")
        choose("Classic")
        page.locator("#visual-choice").select_option("maps")
        expect(root).to_have_attribute("data-mode", "classic")
        expect(page.locator("#dd-maps")).to_be_visible()
        page.reload()
        expect(root).to_have_attribute("data-mode", "classic")
        choose("Dark")
        assert page.evaluate("getComputedStyle(document.documentElement).colorScheme") == "dark"
        page.set_viewport_size({"width": 1280, "height": 850})
        for path in ("community", "news", "link", "webring", "site-map"):
            page.goto(f"{base}/v2/{path}/")
            expect(root).to_have_attribute("data-mode", "dark")
            choose("Classic")
            choose("Dark")
        page.emulate_media(media="print")
        expect(picker).to_be_hidden()
        page.emulate_media(media="screen")
        choose("Light")
        page.goto(base + "/v2/")
        expect(root).to_have_attribute("data-mode", "light")
        assert not errors, errors
    finally:
        context.close()
