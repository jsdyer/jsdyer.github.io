"""Rain Barrel's daily balance, controls and historical handoff."""
from urllib.parse import parse_qs, urlsplit


def check_downpour(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + "/")
        page.select_option("#visual-choice", "downpour")
        page.locator("#dp-controls").wait_for()
        assert "12.8 mm × 50 m² × 80% = 512 L" in page.inner_text("#dp-equation")
        assert "takes 5 mm" in page.inner_text("#dp-equation")
        assert page.inner_text("#dp-kept") == "200 L"
        assert page.inner_text("#dp-spilled") == "312 L"
        assert page.locator("#dp-overflow").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.click("#dp-light")
        assert "Simulated" in page.inner_text("#dp-mode")
        assert page.inner_text("#dp-kept") == "80 L"
        assert page.text_content("#dp-percent") == "40%"
        assert not page.locator("#dp-overflow").is_visible()
        page.fill("#dp-roof", "125")  # Exactly full, no spill.
        assert page.text_content("#dp-percent") == "100%"
        assert page.inner_text("#dp-spilled") == "0 L"
        assert not page.locator("#dp-overflow").is_visible()
        page.fill("#dp-capacity", "150")
        assert page.inner_text("#dp-spilled") == "50 L"
        target = urlsplit(page.get_attribute("#dp-tool", "href"))
        assert target.hostname == "coolcode.ca" and target.path == "/rainbarrel/"
        assert parse_qs(target.fragment) == {k: [str(v)] for k, v in dict(
            a=1102912, b=8202251, month="2025-07", day=8, roof=125,
            capacity=150, draw=20, rate=80, edition="2026-12-18").items()}

        page.press("#dp-rainfall", "Home")
        assert page.inner_text("#dp-kept") == page.inner_text("#dp-spilled") == "0 L"
        page.press("#dp-rainfall", "ArrowRight")
        assert page.inner_text("#dp-kept") == "10 L"
        page.click("#dp-reset")
        assert "Fort Langley" in page.inner_text("#dp-mode")
        assert page.inner_text("#dp-spilled") == "312 L"

        page.set_viewport_size({"width": 1280, "height": 900})
        page.goto(base + "/downpour/")
        page.locator("#dp-controls").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator('#dd-downpour a[href*="CLIMATE_IDENTIFIER=1102912"]').is_visible()
        page.fill("#dp-rainfall", "0.1")
        page.fill("#dp-roof", "5")
        assert page.inner_text("#dp-kept") == "0.4 L"
        assert page.text_content("#dp-percent") == "<1%"
        assert "takes 50 mm" in page.inner_text("#dp-equation")
        page.fill("#dp-roof", "75")
        assert "takes about 3.33 mm" in page.inner_text("#dp-equation")
        assert not errors, errors
    finally:
        page.close()
