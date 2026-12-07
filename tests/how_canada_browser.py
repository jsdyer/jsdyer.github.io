"""Exercise the public experiments and shared input links using the built pages."""


def check_lessons(browser, url):
    base = url + "/topics/how-canada-works/"
    for width in (320, 1280):
        page = browser.new_page(
            viewport=dict(width=width, height=860), reduced_motion="reduce"
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base)
        assert page.locator("article").count() >= 4
        for card in page.locator("article img").all():
            card.scroll_into_view_if_needed()
            card.evaluate("img => img.decode()")
            assert card.evaluate("""img => {
                const box = img.getBoundingClientRect();
                return Math.abs(box.height - box.width * img.naturalHeight / img.naturalWidth) < 2 &&
                       box.right <= innerWidth && getComputedStyle(img).objectFit === 'contain';
            }""")
        assert page.locator('img[src*="/how-canada-works/previews/"]').count() == 9
        for name in ("applianceplate", "fibrefloor", "riversection", "marginlab"):
            page.goto(base + name + "/")
            page.wait_for_selector("#result strong")
            initial = page.inner_text("#result")
            if name == "applianceplate":
                assert "$26.00" in initial
                page.select_option("#two", "2")
                assert "3726" in page.inner_text("#sourceLinks")
                page.fill("#premium", "-1")
                assert page.is_disabled("#share")
                page.fill("#premium", "20")
            elif name == "fibrefloor":
                assert "52.24 ms" in initial
                page.select_option("#mb", "100000")
                page.locator("#progress").press("Home")
                for expected in (
                    "Request travelling",
                    "Other delay",
                    "Putting the reply",
                    "Reply travelling",
                    "Reply received",
                ):
                    page.click("#step")
                    assert expected in page.inner_text("#elapsed"), page.inner_text(
                        "#elapsed"
                    )
                page.click("#play")
                page.wait_for_function(
                    "document.querySelector('#progress').valueAsNumber > 0"
                )
                page.click("#play")
                assert "Play" in page.inner_text("#play")
            elif name == "riversection":
                assert "22 m³/s" in initial
                page.locator("#speed").press("Home")
                assert "2 m³/s" in page.inner_text("#result")
            else:
                assert "$106.67" in initial
                page.fill("#price", "20")
                assert "-300%" in page.inner_text("#result")
                assert "Gross loss" in page.text_content("#scene")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            changed = page.inner_text("#result")
            assert changed != initial
            page.click("summary")
            assert page.inner_text("#math").strip()
            page.click("#share")
            assert "#" in page.url
            page.reload()
            page.wait_for_selector("#result strong")
            assert changed == page.inner_text("#result")
            page.click("#reset")
            assert initial == page.inner_text("#result")
            assert not errors, errors
        page.close()
