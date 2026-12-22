"""Check V2 entry selection and slow panel requests independently of the live editor."""
from playwright.sync_api import expect


def check_v2_opening(browser, base):
    root = base + "/"
    context = browser.new_context(viewport={"width": 390, "height": 844})
    context.route("**/poll", lambda route: route.fulfill(
        headers={"Access-Control-Allow-Origin": "*"}, json={"active": None, "settings": {}}))

    def open_page(path="", early=None):
        page = context.new_page()
        # Make the first slot predictable for tests of late settings below.
        page.add_init_script("Math.random = () => 0")
        if early:
            page.add_init_script(f"window.coolCodeV2Settings = {{opening:'{early}'}}")
        page.goto(root + path)
        page.wait_for_selector("#data-desk[data-route-ready]")
        return page

    def configure(page, slug):
        page.evaluate("""opening => window.dispatchEvent(
            new CustomEvent('coolcode:v2-settings', {detail:{opening}}))""", slug)

    def check(page, slug):
        expect(page.locator("#visual-choice")).to_have_value(slug)
        expect(page.locator("#dd-" + slug)).to_be_visible()
        tab = page.locator("#dd-tab-" + slug)
        expect(tab).to_have_attribute("aria-selected", "true")
        expect(page.locator("#experiment-lead")).to_have_text(tab.get_attribute("data-lead"))

    try:
        page = open_page(early="shopfronts")
        ids = page.locator('[data-desk-tab]').evaluate_all("rows => rows.map(row => row.dataset.deskTab)")
        assert len(ids) == len(set(ids))
        for i in range(4):
            if i:
                page.reload()
            check(page, ids[i])
            assert page.url == root
        page.locator('#shuffle-visual').click()
        assert page.url != root
        page.go_back()
        check(page, ids[3])
        # At the end of a cycle avoid the previous choice, even if RNG repeats.
        page.evaluate("ids => sessionStorage.setItem('cc-visuals-seen', JSON.stringify(ids.reverse()))", ids)
        page.reload()
        check(page, ids[1])
        page.close()

        page = open_page(early='fixed-shopfronts')
        page.reload()
        check(page, 'shopfronts')
        page.close()

        # Settings can arrive before the navigation script. Entering the landing
        # page keeps its URL and Back restores the configured opening panel.
        page = open_page(early="classroom")
        check(page, "classroom")
        assert page.url == root
        home_title = page.locator("#data-desk").get_attribute("data-home-title")
        assert home_title == page.title() == "CoolCode.ca · Canadian public data tools and calculators"
        length = page.evaluate("history.length")
        page.locator("#visual-choice").select_option("orbit")
        check(page, "orbit")
        assert page.url == root + "orbit/"
        assert page.title() != home_title
        assert page.evaluate("history.length") == length + 1
        page.go_back()
        check(page, "classroom")
        expect(page).to_have_title(home_title)
        assert page.url == root
        page.close()

        # An explicit exhibit or a bookmarked section takes priority.
        for path, slug in [("orbit/", "orbit"), ("#poll", "shopfronts")]:
            page = open_page(path, "bus")
            check(page, slug)
            assert page.url == root + path
            page.close()

        # A late settings event cannot override someone already using the desk.
        page = open_page()
        page.locator("#visual-choice").focus()
        configure(page, "orbit")
        check(page, "shopfronts")
        page.close()

        # Keep the rendered fallback until all files arrive. Respect a manual
        # switch while waiting and leave the fallback usable on download errors.
        for fail in (False, True):
            page = open_page()
            held = []
            page.route("**/*compass*panel*.json", lambda route: held.append(route))
            with page.expect_request("**/*compass*panel*.json"):
                configure(page, "compass")
            check(page, "shopfronts")
            if fail:
                held.pop().abort()
                page.locator("#dd-compass a").wait_for(state="attached")
                check(page, "shopfronts")
                page.unroute("**/*compass*panel*.json")
                page.select_option("#visual-choice", "compass")
                page.click("#dd-compass [data-retry-visual]")
                page.locator("#dd-compass .dd-proof").wait_for(state="attached")
                check(page, "compass")
            else:
                page.locator("#visual-choice").select_option("orbit")
                held.pop().continue_()
                page.locator("#dd-compass .dd-proof").wait_for(state="attached")
                check(page, "orbit")
            page.close()

        # A shared station must survive future changes to the default visual.
        page = open_page()
        configure(page, "lakes")
        check(page, "lakes")
        page.locator("#lv-station").select_option("BAY_SD")
        assert page.url == root + "lakes/?lake=BAY_SD"
        page.reload()
        check(page, "lakes")
        expect(page.locator("#lv-station")).to_have_value("BAY_SD")
    finally:
        context.close()
