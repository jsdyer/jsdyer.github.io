"""Exercise private gift tag entry and print layout without opening a print dialog."""
import re


def check_christmas_tags(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 780})
    try:
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        page.goto(base + "/topics/christmas-in-canada/#gift-tags")
        tags = page.locator("#gift-tags")
        tags.locator(".gt-print").wait_for()
        assert tags.evaluate("el => el.scrollWidth <= el.clientWidth")
        assert tags.locator(".gt-label:visible").count() == 2
        tags.locator("#gt-to").fill("PrivateExample\nAndré & Jo")
        tags.locator("#gt-from").fill("Your cousins")
        tags.locator(".gt-expand").click()
        assert tags.locator(".gt-label:visible").count() == 8
        assert "PrivateExample" in tags.locator(".gt-label").nth(2).inner_text()
        tags.locator("#gt-repeat").uncheck()
        assert "PrivateExample" not in tags.locator(".gt-label").nth(2).inner_text()
        tags.locator("#gt-blank").check()
        assert not any(tags.locator("bdi").all_text_contents())
        tags.locator("#gt-blank").uncheck()
        assert "PrivateExample" in tags.locator(".gt-label").first.inner_text()
        tags.locator("#gt-greeting").select_option("Joyeux Noël")
        assert tags.locator(".gt-line span").first.inner_text() == "À"
        assert not any("PrivateExample" in url for url in requests + [page.url])
        assert page.evaluate("![localStorage, sessionStorage].some(s => JSON.stringify(s).includes('PrivateExample'))")
        tags.locator("#gt-to").fill("W" * 25)
        assert tags.locator(".gt-print").is_disabled()
        tags.locator("#gt-to").fill("W" * 24)
        page.set_viewport_size({"width": 1180, "height": 850})
        page.evaluate("window.print = () => {}")
        for size in ("Letter", "A4"):
            tags.locator(".gt-print").click()
            page.wait_for_selector("body.gt-printing")
            page.emulate_media(media="print")
            assert tags.locator(".gt-controls").is_hidden()
            assert tags.locator(".gt-label:visible").count() == 8
            pdf = page.pdf(format=size)
            assert len(re.findall(rb"/Type\s*/Page\b", pdf)) == 1
            page.evaluate("dispatchEvent(new Event('afterprint'))")
            assert tags.locator(".gt-sheets").is_hidden()
            page.emulate_media(media="screen")
        tags.locator("#gt-style").select_option("ink")
        assert not tags.locator(".gt-label img").count()
        tags.locator("#gt-to").fill("\n".join(f"Name {i}" for i in range(9)))
        tags.locator(".gt-print").click()
        page.wait_for_selector("body.gt-printing")
        page.emulate_media(media="print")
        assert len(re.findall(rb"/Type\s*/Page\b", page.pdf(format="Letter"))) == 2
    finally:
        page.close()
