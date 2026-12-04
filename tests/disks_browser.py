"""Exercise the floppy stack and transfer comparison with no real files or network services."""


def check_disks(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        page.goto(base + "/v2/")
        page.locator("#data-desk[data-route-ready]").wait_for()
        page.select_option("#visual-choice", "disks")
        page.locator("#fd-example:enabled").wait_for()
        assert page.inner_text("#fd-count") == "4 floppy disks"
        assert "627,008" in page.inner_text("#fd-note")
        assert page.locator("#fd-lines strong").all_text_contents()[1:4] == ["12 min 32 s", "8 s", "40 ms"]
        page.select_option("#fd-after", "3600")
        assert "Done" in page.locator("#fd-lines li").first.inner_text()
        page.select_option("#fd-example", "1.457664")
        assert page.inner_text("#fd-count") == "1 floppy disk"
        assert page.get_attribute("#fd-used", "width") == "122"
        page.fill("#fd-size", "1.457665")
        assert "1 byte on the last" in page.inner_text("#fd-note")
        page.fill("#fd-size", "0")
        assert page.is_visible("#fd-warning") and not page.is_visible("#fd-result")
        page.select_option("#fd-example", "4700")
        assert page.inner_text("#fd-count") == "3,225 floppy disks"
        assert page.locator("#fd-pile > use").count() == 5
        assert "last six disks" in page.inner_text("#fd-caption")
        page.fill("#fd-rate", "3000")
        assert page.inner_text("#fd-extra strong") == "13 s"
        page.fill("#fd-rate", "-1")
        assert page.is_visible("#fd-rate-warning") and not page.is_visible("#fd-extra")
        page.set_input_files("#fd-local", {"name": "private.txt", "mimeType": "text/plain", "buffer": b"hello"})
        assert page.inner_text("#fd-bytes") == "5 bytes"
        assert "private.txt" not in page.content() + page.url
        assert page.eval_on_selector("#fd-local", "el => !el.files.length")
        assert "1,457,152 bytes left" in page.inner_text("#fd-note")
        for width in (320, 480, 780, 1280):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.eval_on_selector("#dd-disks", "el => el.scrollWidth <= el.clientWidth"), width
        assert not errors, errors
    finally:
        page.close()

    static = browser.new_page(java_script_enabled=False)
    try:
        static.goto(base + "/v2/disks/")
        assert static.is_visible("#fd-count") and static.inner_text("#fd-count") == "4 floppy disks"
        assert static.is_disabled("#fd-example")
    finally:
        static.close()
