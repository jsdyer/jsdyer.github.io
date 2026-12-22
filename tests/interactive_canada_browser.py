"""Check the public collection and V2 host without depending on live project deployments."""
from playwright.sync_api import expect


from browser_images import check_image


def check_interactive_canada(browser, base):
    page = browser.new_page(viewport={"width":320, "height":780})
    requests = []

    def embed(route):
        requests.append(route.request.url)
        route.fulfill(content_type="text/html", body='<main id="play" style="height:720px">Test activity</main>')

    try:
        page.route("**/*?embed=1*", embed)
        page.goto(base + "/topics/interactive-canada/")
        cards = page.locator("#activities article a")
        sky = page.locator("#activities .pair article a")
        assert [a.get_attribute("href") for a in sky.all()] == ["/skygeometry/#play", "/planetpapers/#play"]
        assert sky.first.bounding_box()["y"] < sky.last.bounding_box()["y"]
        page.set_viewport_size({"width":1100, "height":780})
        assert sky.first.bounding_box()["y"] == sky.last.bounding_box()["y"]
        page.set_viewport_size({"width":320, "height":780})
        for image in cards.locator("img").all():
            check_image(image)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.select_option("#pb-exchange","863")
        page.locator("#pb-ports button").last.click()
        expect(page.locator("#pb-ports button").last).to_have_attribute("aria-pressed","true")
        paths = [a.get_attribute("href").split("#")[0] for a in cards.all()]
        page.goto(base + "/shopfronts/")
        assert not requests
        options = page.locator('#visual-choice optgroup[label="Interactive Canada"] option')
        assert options.count() == len(paths)
        for option,path in zip(options.all(),paths):
            page.select_option("#visual-choice",option.get_attribute("value"))
            frame = page.locator(".play-window iframe")
            expect(frame).to_have_count(1)
            expect(frame).to_have_attribute("src",path+"?embed=1#play")
            expect(page.frame_locator(".play-window iframe").locator("#play")).to_be_visible()
            page.wait_for_function("document.querySelector('.play-window iframe').clientHeight >= 720")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.select_option("#visual-choice","orbit")
        expect(page.locator(".play-window iframe")).to_have_count(0)
        assert len(requests) == len(paths)
        page.route("**/*?embed=1*",lambda route:route.fulfill(status=404,body="Missing"))
        page.goto(base+"/checkout/")
        expect(page.locator("#dd-checkout .play-window")).to_contain_text("full tool")
        expect(page.locator('#dd-checkout a[href="https://coolcode.ca/priceatlas/#play"]')).to_be_visible()
    finally:
        page.close()
