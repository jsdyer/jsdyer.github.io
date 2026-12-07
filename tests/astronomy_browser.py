"""Exercise the NASA panel offline, including missing editions and third-party rights."""


def check_astronomy(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    nasa = "https://science.nasa.gov/"
    photo = dict(date="2026-12-04", title="Mercury", copyright="ESA CC BY-SA 3.0 IGO",
                 media_type="image", url=nasa+"photo", page_url=nasa+"article")
    private = dict(photo, date="2026-12-03", title="Nebula", copyright="A photographer",
                   url=nasa+"private", page_url=nasa+"nebula")
    video = dict(private, date="2026-12-02", media_type="video", page_url=nasa+"film")
    deep = dict(private, date="2026-12-07", title="Deep Andromeda", copyright="Kay Ogetay",
                url=nasa+"original", page_url=nasa+"deep")
    parker = dict(video, date="2026-12-06", title="Parker: Sounds of the Solar Wind")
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
        "apod": [private, video, photo, parker, deep, dict(photo, page_url="javascript:void(0)")], "earth": earth}))
    page.goto(base+"/#astronomy")
    panel = page.locator("#astronomy")
    days = panel.locator("select")
    days.wait_for()
    panel.scroll_into_view_if_needed()
    assert days.locator("option").count() == 3
    assert panel.locator("h3").inner_text() == deep["title"]
    assert "GALEX" in panel.locator("figcaption").inner_text()
    assert "Another view" in panel.locator("figcaption").inner_text()
    assert panel.locator("#astro-credit a").get_attribute("href") == deep["url"]
    assert panel.locator("#astro-story").get_attribute("href") == deep["page_url"]
    assert panel.locator("#astro-photo img").evaluate("async i=>{await i.decode();return i.naturalWidth}") > 300
    assert panel.locator('a[href="/nasa/"]').is_visible()
    assert panel.evaluate("el => el.scrollWidth <= el.clientWidth")
    assert panel.locator('#astro-other a[href="'+private["url"]+'"]').count()==1
    assert panel.locator('#astro-other a[href="'+video["page_url"]+'"]').count()==1
    previous = panel.locator("#astro-photo img").element_handle()
    days.select_option(parker["date"])
    previous.evaluate("img => img.dispatchEvent(new Event('error'))")
    previous.dispose()
    assert "Watch" in panel.locator("#astro-story").inner_text()
    assert panel.locator("img").get_attribute("src").endswith("parker.png")
    assert not panel.locator("iframe").count()
    assert not panel.locator("#astro-credit a").count()
    days.select_option(photo["date"])
    assert panel.locator("#astro-photo img").get_attribute("src")==photo["url"]
    assert panel.locator("figcaption a").get_attribute("href").endswith("/by-sa/3.0/igo/")
    assert panel.locator("#astro-credit").inner_text()==""
    assert not set(requested).intersection([earth["image"],private["url"],deep["url"]])
    # A broken preview moves to the external links, leaving a credited image.
    panel.locator("#astro-photo img").dispatch_event("error")
    assert panel.locator('#astro-other a[href="'+photo["page_url"]+'"]').count()==1
    panel.locator("#astro-photo img").dispatch_event("error")
    assert panel.locator('#astro-latest a').first.get_attribute('href') == deep["page_url"]
    assert panel.locator("h3").inner_text()==parker["title"]
    panel.locator("#astro-photo img").dispatch_event("error")
    assert "NASA archive" in panel.locator("h3").inner_text()
    assert days.is_hidden() and panel.locator("img").is_visible()
    # Never match a manually reviewed companion on date alone.
    page.route("**/captures/2026-12-04.json", lambda r: r.fulfill(json={
        "apod":[dict(deep,title="A different object"),photo]}))
    page.reload()
    panel.locator("#astro-latest").wait_for()
    assert panel.locator("h3").inner_text()==photo["title"]
    assert "A different object" in panel.locator("#astro-latest").inner_text()
    page.route("**/nasa/data/index.json", lambda r: r.fulfill(status=503))
    page.reload()
    assert panel.locator('#astro-story').get_attribute('href') == nasa+"apod/"
    assert days.is_hidden() and panel.locator("img").is_visible()
    page.context.close()
