"""Exercise the generated project notebook and its toolbar without live requests."""
from urllib.parse import urlsplit


def check(browser, dist):
    def local(route):
        url = urlsplit(route.request.url)
        path = dist / url.path.lstrip("/")
        if path.is_dir():
            path = path / "index.html"
        if url.hostname == "coolcode.ca" and path.is_file():
            route.fulfill(path=path)
        else:
            route.abort()

    url = "https://coolcode.ca/lessons/"
    ctx = browser.new_context(viewport={"width": 1280, "height": 844})
    ctx.add_init_script("Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})")
    ctx.route("**/*", local)
    page = ctx.new_page()
    page.goto(url)
    page.locator("cc-finder").wait_for()
    active = page.locator("#reading article:visible")
    assert active.count() == 1
    page.locator('[data-filter="Robot visits"]').click()
    assert active.get_attribute("data-topic") == "Robot visits"
    page.locator('#lesson-list a[href="#missing-folder"]').click()
    assert page.url == url + "#missing-folder"
    page.go_back()
    assert active.get_attribute("data-topic") == "Robot visits"
    page.locator("#reset-list").click()
    search = page.get_by_role("searchbox", name="Search lessons")
    search.fill("ClOuDfLaRe 403")
    assert page.locator('#lesson-list a[href="#two-requests"]').is_visible()
    search.fill("no-such-lesson-in-the-index")
    assert not active.count() and page.locator("#restore").is_visible()
    page.locator("#restore").click()
    page.goto(url + "#permit-dates")
    page.locator("#permit-dates").wait_for()
    for width in (320, 390, 1280):
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if width < 760:
            page.locator(".picker").click()
            page.locator('#lesson-list a[href="#december-32"]').click()
            assert not page.locator("#lesson-list").is_visible()
            assert active.get_attribute("id") == "december-32"
    page.locator("#next").click()
    assert active.get_attribute("id") != "december-32"
    page.locator("#back").click()
    assert active.get_attribute("id") == "december-32"
    ctx.close()

    plain = browser.new_page(java_script_enabled=False)
    plain.route("**/*", local)
    plain.goto(url + "#honey")
    assert plain.locator("#honey").is_visible()
    assert plain.locator("#reading article:visible").count() == plain.locator("#lesson-list a").count()
    assert not plain.locator(".controls").is_visible()
    plain.close()
