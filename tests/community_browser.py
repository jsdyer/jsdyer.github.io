"""Exercise the unlisted, browser-only discussion preview at phone width."""
from urllib.parse import unquote

from playwright.sync_api import expect


def check_community(browser, base):
    context = browser.new_context(viewport={"width": 320, "height": 800})
    page = context.new_page()
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: requests.append((request.method, unquote(request.url))))
    title = "CommunityPreviewTest rail maps"
    reply = "MyLocalReplyTest <b>with a source</b>"
    author, responder = "MapReaderTest", "HarbourReaderTest"

    def button(label):
        return page.get_by_role("button", name=label, exact=True)

    try:
        page.goto(base + "/v2/")
        community = page.get_by_role("link", name="Community", exact=True)
        assert community.evaluate("(a) => a.pathname === '/v2/community/'")
        for width in (768, 320):
            page.set_viewport_size({"width": width, "height": 800})
            expect(community).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        discuss = page.locator("#discuss-view")
        assert discuss.evaluate("(a) => new URL(a.href).searchParams.get('view')") == "shopfronts"
        page.locator("#visual-choice").select_option("maps")
        assert discuss.evaluate("(a) => new URL(a.href).searchParams.get('view')") == "maps"
        requests.clear()
        discuss.click()
        assert "noindex" in page.locator('meta[name=robots]').get_attribute("content")
        expect(page.locator("#attachment")).to_have_value("view:maps")
        expect(page.locator("#compose")).to_be_visible()
        assert page.locator("dialog").evaluate("(d) => d.scrollWidth <= d.clientWidth")
        page.locator("#kind").select_option(label="Tool idea")
        page.locator("#author").fill(author)
        page.locator("#subject").fill(title)
        page.locator("#message").fill("Could we compare these streets with transit maps?")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        button("Save discussion").click()
        page.locator("#search").fill("CommunityPreviewTest")
        expect(page.get_by_text(title, exact=True)).to_be_visible()
        expect(page.locator('#threads a[href="../maps/"]')).to_be_visible()
        thread = page.locator("details[open]")
        expect(thread.locator("summary .byline bdi")).to_have_text(author)
        expect(thread.locator(".reply-name")).to_have_value(author)
        thread.locator(".reply-name").fill(responder)
        page.locator("textarea:visible").fill(reply)
        button("Save reply").click()
        expect(page.get_by_text(reply, exact=True)).to_be_visible()
        button("Save thread").click()
        button("Vote for idea").click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        # A separate browser profile sharing the same URL sees only the examples.
        visitor = browser.new_page()
        try:
            visitor.goto(base + "/v2/community/")
            visitor.locator("#search").fill("CommunityPreviewTest")
            expect(visitor.get_by_text(title, exact=True)).to_have_count(0)
        finally:
            visitor.close()

        page.goto(base + "/v2/community/")
        page.locator("#filter").select_option(label="Saved")
        expect(page.get_by_text(title, exact=True)).to_be_visible()
        page.get_by_text(title, exact=True).click()
        expect(page.get_by_text(reply, exact=True)).to_be_visible()
        expect(thread.locator("summary .byline bdi")).to_have_text(author)
        expect(thread.locator(".reply .byline bdi")).to_have_text(responder)
        for name in (author, responder):
            page.locator("#search").fill(name.lower())
            expect(thread).to_be_visible()
        page.locator("#search").fill("")
        button("Remove vote").click()
        button("Unsave thread").click()
        expect(page.get_by_text(title, exact=True)).not_to_be_visible()
        button("Start a discussion").click()
        expect(page.locator("#author")).to_have_value(responder)
        page.locator("#lookup").fill("Planet Papers")
        page.locator("#attachment").select_option("tool:planetpapers")
        page.locator("#lookup").fill("Springfield")
        page.locator("#attachment").select_option("fact:postmarks-springfields")
        button("Cancel").click()
        page.evaluate("localStorage.setItem('unrelated-preference', 'keep')")
        page.once("dialog", lambda dialog: dialog.accept())
        button("Clear preview data").click()
        page.reload()
        assert page.evaluate("localStorage.getItem('unrelated-preference')") == "keep"
        page.locator("#search").fill("CommunityPreviewTest")
        expect(page.get_by_text(title, exact=True)).to_have_count(0)
        button("Start a discussion").click()
        expect(page.locator("#author")).to_have_value("")
        page.locator("#subject").fill("No nickname")
        page.locator("#message").fill("Testing the default name")
        button("Save discussion").click()
        expect(thread.locator("summary .byline bdi")).to_have_text("Guest")

        # The previous preview stored no authors and used plain strings for replies.
        page.evaluate("""localStorage.setItem('coolcode:v2:community:1', JSON.stringify({
          posts: [{id:'old', kind:'Question', title:'Older thread', body:'Kept my notes', attachment:''}],
          replies: {old:['An older reply']}, saved:['old'], votes:[]
        }))""")
        page.reload()
        page.get_by_text("Older thread", exact=True).click()
        expect(thread.locator("summary .byline bdi")).to_have_text("Guest")
        expect(thread.locator(".reply")).to_contain_text("An older reply")
        expect(thread.locator(".reply .byline bdi")).to_have_text("Guest")
        thread.locator(".reply-name").fill(responder)
        thread.locator("textarea").fill("New reply")
        button("Save reply").click()
        page.reload()
        page.get_by_text("Older thread", exact=True).click()
        expect(thread.locator(".reply")).to_have_count(2)
        expect(thread.locator(".reply").first).to_contain_text("An older reply")
        expect(thread.locator(".reply .byline bdi").last).to_have_text(responder)
        for method, url in requests:
            assert method == "GET" and url.startswith(base + "/"), (method, url)
            assert "CommunityPreviewTest" not in url and "MyLocalReplyTest" not in url, url
            assert author not in url and responder not in url, url
        assert not errors, errors
    finally:
        context.close()
