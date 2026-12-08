"""Exercise the rendered APOD feature with deterministic still, video and failure cases."""


def check_astronomy(browser, base):
    import json, sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import apod_panel

    page = browser.new_page(viewport={"width": 320, "height": 800})
    nasa = "https://science.nasa.gov/"
    deep = dict(
        date="2026-12-07",
        title="Deep Andromeda",
        credit="Kay Ogetay",
        photo=nasa + "deep.jpg",
        page=nasa + "image-article/deep/",
        video=False,
    )
    video = dict(
        deep,
        date="2026-12-06",
        title="Solar wind",
        video=True,
        photo="",
        page=nasa + "image-article/solar/",
    )

    def home(r):
        response = r.fetch()
        html = response.text()
        pos = html.index('<section id="astronomy"')
        end = html.index("</section>", pos) + len("</section>")
        r.fulfill(
            response=response,
            body=html[:pos] + apod_panel.render([deep, video]) + html[end:],
        )

    page.route(base + "/", home)
    page.route(
        nasa + "**",
        lambda r: r.fulfill(
            content_type="image/svg+xml",
            body='<svg xmlns="http://www.w3.org/2000/svg" width="90" height="90"/>',
        ),
    )
    page.goto(base + "/#astronomy")
    panel = page.locator("#astronomy")
    days = panel.locator("select")
    days.wait_for()
    assert "Kay Ogetay" in panel.locator("figcaption").inner_text()
    assert panel.locator("#astro-photo").get_attribute("href") == deep["page"]
    assert panel.locator("img").get_attribute("src") == deep["photo"]
    assert panel.evaluate("e=>e.scrollWidth<=e.clientWidth")
    days.select_option(video["date"])
    assert not panel.locator("iframe,img").count()
    assert panel.locator("#astro-story").get_attribute("href") == video["page"]
    page.reload()
    assert days.input_value() == video["date"]
    days.select_option(deep["date"])
    panel.locator("img").dispatch_event("error")
    assert panel.locator("#astro-photo").get_attribute("href") == deep["page"]
    assert not panel.locator("img").count()
    page.context.close()
