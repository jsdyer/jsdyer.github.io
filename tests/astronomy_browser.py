"""Exercise the NASA panel offline, including missing editions and third-party rights."""


def check_astronomy(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    nasa = "https://science.nasa.gov/"
    photo = dict(date="2026-12-04", title="Mercury", copyright="ESA CC BY-SA 3.0 IGO",
                 media_type="image", url=nasa+"photo", page_url=nasa+"article")
    private = dict(photo, date="2026-12-03", title="Nebula", copyright="A photographer",
                   url=nasa+"private", page_url=nasa+"nebula")
    video = dict(private, date="2026-12-02", media_type="video", page_url=nasa+"film")
    earth = dict(taken="2026-11-30T12:00:00Z", image=nasa+"earth", full=nasa+"full")
    requested = []

    def image(route):
        requested.append(route.request.url)
        route.fulfill(content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="90" height="90"/>')

    page.route(nasa+"**", image)
    page.route("**/nasa/data/index.json", lambda r: r.fulfill(json={
        "captures": [{"date": "2026-12-05"}, {"date": "2026-12-04"}]}))
    page.route("**/captures/2026-12-05.json", lambda r: r.fulfill(status=503))
    page.route("**/captures/2026-12-04.json", lambda r: r.fulfill(json={
        "apod": [private, video, photo, dict(photo, page_url="javascript:void(0)")], "earth": earth}))
    page.goto(base+"/#astronomy")
    panel = page.locator("#astronomy")
    days = panel.locator("select")
    days.wait_for()
    panel.scroll_into_view_if_needed()
    assert days.locator("option").count() == 3
    assert panel.locator("h3").inner_text() == "Mercury"
    assert panel.locator("figcaption a").get_attribute("href").endswith("/by-sa/3.0/igo/")
    assert panel.locator('a[href="/nasa/"]').is_visible()
    assert panel.evaluate("el => el.scrollWidth <= el.clientWidth")
    previous = panel.locator("#astro-photo img").element_handle()
    days.select_option(private["date"])
    # A late failure from a detached image must leave the new edition alone.
    previous.evaluate("img => img.dispatchEvent(new Event('error'))")
    previous.dispose()
    assert panel.locator("#astro-story").get_attribute("href") == private["page_url"]
    assert panel.locator("figure").is_hidden() and not panel.locator("img").count()
    assert "A photographer" in panel.locator("#astro-credit").inner_text()
    assert panel.locator("#astro-credit a").get_attribute("href") == private["url"]
    assert "Nebula" in panel.locator("#astro-story").inner_text()
    assert earth["image"] not in requested
    days.select_option(video["date"])
    assert "Watch" in panel.locator("#astro-story").inner_text()
    assert not panel.locator("iframe").count()
    assert not panel.locator("#astro-credit a").count()
    assert private["url"] not in requested and panel.locator("figure").is_hidden()
    days.select_option(photo["date"])
    assert panel.locator("img").get_attribute("src")==photo["url"]
    assert panel.locator("#astro-credit").inner_text()==""
    panel.locator("#astro-photo img").dispatch_event("error")
    assert panel.locator("figure").is_hidden()
    assert panel.locator("#astro-story").get_attribute("href") == photo["page_url"]
    assert "Preview unavailable" in panel.locator("#astro-credit").inner_text()
    assert earth["image"] not in requested
    page.route("**/nasa/data/index.json", lambda r: r.fulfill(status=503))
    page.reload()
    assert panel.locator('#astro-story').get_attribute('href') == nasa+"apod/"
    assert days.is_hidden()
    page.context.close()
