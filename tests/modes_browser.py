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
        page.goto(base + "/shopfronts/")
        expect(root).to_have_attribute("data-mode", "light")
        choose("Classic")
        # Small screens intentionally give the picker its own row beside the arrows.
        mobile = page.locator(".visual-picker label").bounding_box()
        arrow = page.locator("#next-visual").bounding_box()
        assert abs(mobile["y"] - arrow["y"]) < 1 and mobile["height"] == arrow["height"]
        page.locator("#visual-choice").select_option("maps")
        expect(root).to_have_attribute("data-mode", "classic")
        expect(page.locator("#dd-maps")).to_be_visible()
        page.reload()
        expect(root).to_have_attribute("data-mode", "classic")
        choose("Dark")
        assert page.evaluate("getComputedStyle(document.documentElement).colorScheme") == "dark"
        page.set_viewport_size({"width": 1280, "height": 850})
        page.evaluate("document.fonts.ready")
        rail = page.locator(".dd-top")
        assert rail.evaluate("el => el.scrollWidth > el.clientWidth")
        for mode in ("Light", "Classic", "Dark"):
            choose(mode)
            assert rail.evaluate("el => getComputedStyle(el).scrollbarWidth === 'none'")
            page.locator("#next-visual").click()
            tab = rail.locator('[aria-selected="true"]').bounding_box()
            menu = page.locator(".visual-picker label").bounding_box()
            strip = rail.bounding_box()
            assert abs(tab["y"] - menu["y"]) < 1, (mode, tab, menu)
            assert abs(tab["height"] - menu["height"]) < 1, (mode, tab, menu)
            assert strip["x"] - 1 <= tab["x"] <= strip["x"] + strip["width"] - tab["width"] + 1
            page.locator("#previous-visual").click()
        paths = ["news", "link", "site-map"]
        if page.locator("#discuss-view").count():
            paths.append("community")
        if page.locator('.ring-card').count():
            paths.append("webring")
        for path in paths:
            page.goto(f"{base}/{path}/")
            expect(root).to_have_attribute("data-mode", "dark")
            choose("Classic")
            choose("Dark")
        page.emulate_media(media="print")
        expect(picker).to_be_hidden()
        page.emulate_media(media="screen")
        choose("Light")
        page.goto(base + "/")
        expect(root).to_have_attribute("data-mode", "light")
        assert not errors, errors
    finally:
        context.close()
