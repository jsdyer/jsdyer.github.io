"""Exercise the shared homepage poll and the separate local discussion preview."""
import re
from urllib.parse import unquote, urlsplit
from uuid import UUID

from playwright.sync_api import expect


def check_community(browser, base):
    if not check_polls(browser, base):
        return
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
        page.goto(base + "/")
        community = page.get_by_role("link", name="Forum", exact=True)
        assert community.evaluate("(a) => a.pathname === '/community/'")
        for width in (768, 320):
            page.set_viewport_size({"width": width, "height": 800})
            expect(community).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        discuss = page.locator("#discuss-view")
        assert discuss.evaluate("(a) => new URL(a.href).searchParams.get('view')") == page.input_value("#visual-choice")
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
            visitor.goto(base + "/community/")
            visitor.locator("#search").fill("CommunityPreviewTest")
            expect(visitor.get_by_text(title, exact=True)).to_have_count(0)
        finally:
            visitor.close()

        page.goto(base + "/community/")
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


def check_polls(browser, base):
    # Both independent browser profiles talk to the same simulated Worker.
    # Never send a test ballot to production, even if the configured origin changes.
    votes, errors = {}, []
    options = {
        "prices": "Grocery prices in more communities",
        "inspections": "Restaurant inspections in more regions",
        "permits": "Building permits in more cities",
        "waits": "Surgery waits for more procedures",
        "history": "More historic places on the map",
        "other": "Something else",
    }
    active = "expand-1"
    title = "Which CoolCode tool should I expand next?"
    manual = dict.fromkeys(options, 0)
    settings = {"announcement": "", "links": []}
    failure = 503
    traffic = []

    def receive(route):
        request = route.request
        headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, POST",
                   "Access-Control-Allow-Headers": "Content-Type", "Cache-Control": "no-store"}
        if request.method == "OPTIONS":
            route.fulfill(status=204, headers=headers)
            return
        host = urlsplit(request.url).hostname
        traffic.append((host, request.method))
        if host == "intake.coolcode.ca":
            assert request.method == "GET" and request.post_data is None
        else:
            assert host == "collector.test"
        if failure:
            route.fulfill(status=failure, headers=headers, json={"error": "Test failure"})
            return
        choice = None
        if request.method == "GET":
            assert not urlsplit(request.url).query
        else:
            assert request.method == "POST"
            data = request.post_data_json
            if data["poll"] != active:
                route.fulfill(status=409, headers=headers, json={"error": "Poll changed"})
                return
            assert set(data) <= {"token", "choice", "poll"}
            token = data["token"]
            assert UUID(token).version == 4 and token not in request.url
            if "choice" in data:
                if data["choice"] is None:
                    votes.pop(token, None)
                else:
                    assert data["choice"] in options
                    votes[token] = data["choice"]
            choice = votes.get(token)
        poll = {
            "poll": active, "title": title,
            "options": [{"id": key, "label": label} for key, label in options.items()],
            "counts": {key: list(votes.values()).count(key) for key in options},
            "manual": manual, "created": "2026-12-06T01:00:00Z", "closed": None,
        }
        reply = ({"active": poll if active else None, "settings": settings}
                 if request.method == "GET" else {**poll, "choice": choice})
        route.fulfill(headers=headers, json=reply)

    context = browser.new_context(viewport={"width": 320, "height": 820})
    other = browser.new_context()
    try:
        for profile in (context, other):
            profile.route("**/assets/service.mjs*", lambda route: route.fulfill(
                content_type="text/javascript", body='export const SERVICE = "https://collector.test";'))
            profile.route(re.compile(r"^https://[^/]+/poll(?:[?].*)?$"), receive)
            profile.on("page", lambda p: p.on("pageerror", lambda e: errors.append(str(e))))

        page, visitor = context.new_page(), other.new_page()
        featured = page.locator("[data-featured-poll]")
        second = visitor.locator("[data-featured-poll]")
        total = featured.locator(".cc-total")
        status = featured.locator(".cc-poll-status")

        def click(poll, name):
            poll.get_by_role("button", name=name, exact=True).click()

        page.goto(base + "/#poll")
        expect(status).to_have_text(re.compile(r"unavailable|could not|try again|unable|failed", re.I))
        expect(featured).not_to_contain_text("No votes yet")
        failure = None
        click(featured, "Refresh results")
        expect(total).to_have_text("No votes yet")
        featured.locator('input[value="prices"]').check()
        assert not votes
        assert traffic[:3] == [("intake.coolcode.ca", "GET"), ("collector.test", "GET"),
                               ("collector.test", "GET")]

        failure = 429
        click(featured, "Vote")
        expect(status).to_have_text(re.compile(r"wait|later|limit|too many", re.I))
        expect(total).to_have_text("No votes yet")
        assert not votes
        failure = None
        click(featured, "Vote")
        expect(total).to_have_text("1 vote")
        page.reload()
        expect(featured.locator('input[value="prices"]')).to_be_checked()
        expect(total).to_have_text("1 vote")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        traffic.clear()
        visitor.goto(base + "/#poll")
        expect(second.locator(".cc-total")).to_have_text("1 vote")
        expect(second.locator("input:checked")).to_have_count(0)
        assert traffic == [("intake.coolcode.ca", "GET")]
        second.locator('input[value="permits"]').check()
        click(second, "Vote")
        expect(second.locator(".cc-total")).to_have_text("2 votes")
        click(featured, "Refresh results")
        expect(total).to_have_text("2 votes")
        expect(featured.locator(".cc-results")).to_contain_text("50%")

        featured.locator('input[value="permits"]').check()
        click(featured, "Change vote")
        expect(featured.locator(".cc-results")).to_contain_text("100%")
        expect(total).to_have_text("2 votes")
        assert list(votes.values()) == ["permits", "permits"]
        click(featured, "Withdraw vote")
        expect(total).to_have_text("1 vote")
        expect(featured.locator("input:checked")).to_have_count(0)
        visitor.reload()
        expect(second.locator(".cc-total")).to_have_text("1 vote")
        expect(second.locator('input[value="permits"]')).to_be_checked()

        # A new question, offline ballots and homepage links need no static rebuild.
        # The old selection must not carry over, even in a profile that already voted.
        active = "test-2"
        title = "Which city should I add next?"
        options = {"option-1": "Victoria", "option-2": "Moncton"}
        manual = {"option-1": 3, "option-2": 1}
        votes.clear()
        settings = {"announcement": "New city comparisons are ready.",
                    "links": [{"title": "Browse comparisons", "url": "/metroeconomy/"}]}
        second.locator('input[value="prices"]').check()
        click(second, "Change vote")
        expect(second.locator(".cc-poll-status")).to_contain_text("poll changed")
        assert not votes
        click(second, "Refresh results")
        expect(second).to_contain_text(title)
        expect(second.locator(".cc-total")).to_have_text("4 votes")
        expect(second.locator(".cc-results")).to_contain_text("75%")
        expect(second.locator("input:checked")).to_have_count(0)
        second.locator('input[value="option-2"]').check()
        click(second, "Vote")
        expect(second.locator(".cc-total")).to_have_text("5 votes")
        expect(second.locator(".cc-results")).to_contain_text("60%")
        expect(second).to_contain_text("1 online · 4 added by Jeffrey")
        for path in ("/", "/v1/"):
            visitor.goto(base + path)
            notice = visitor.locator("#home-notice")
            expect(notice).to_contain_text(settings["announcement"])
            link = notice.get_by_role("link", name="Browse comparisons")
            expect(link).to_be_visible()
            assert urlsplit(link.get_attribute("href")).path == "/metroeconomy/"
            expect(second.locator(".cc-total")).to_have_text("5 votes")
            expect(second.locator('input[value="option-2"]')).to_be_checked()

        active = None
        click(second, "Refresh results")
        expect(second.locator(".cc-poll-status")).to_contain_text("closed")
        expect(second.locator("fieldset")).to_be_hidden()
        expect(notice).to_be_visible()
        assert not errors, errors

        if not page.locator("#discuss-view").count():
            # Quake Echo has valid /quakeecho/community/<town>/ pages. Only
            # the forum route (including queries and relative links) is paused.
            forum = page.locator("a[href]").evaluate_all(
                'links => links.filter(a => /^\\/community(?:\\/|$)/.test(a.pathname)).map(a => a.href)')
            assert not forum, forum
            return False
        href = featured.get_by_role("link", name="Discuss this poll").get_attribute("href")
        board = context.new_page()
        writes = []
        board.on("request", lambda r: writes.append(r.url) if r.method != "GET" else None)
        board.goto(base + href)
        poll = board.locator("#thread-poll[open]")
        expect(poll.locator('a[href="/#poll"]')).to_be_visible()

        board.get_by_role("button", name="Start a poll", exact=True).click()
        board.locator("#subject").fill("Where should we look next?")
        board.locator("#poll-options").fill("Yukon\nyukon")
        board.get_by_role("button", name="Save discussion").click()
        assert not board.locator("#poll-options").evaluate("(x) => x.checkValidity()")
        board.locator("#poll-options").fill("Yukon\nNova Scotia\nNunavut")
        board.get_by_role("button", name="Save discussion").click()
        mine = board.locator("details[open]:not(#thread-poll)")
        mine.get_by_role("button", name="Nunavut").click()
        assert board.evaluate("document.documentElement.scrollWidth <= innerWidth")
        board.reload()
        board.locator("#filter").select_option("Poll")
        board.locator("#search").fill("Nunavut")
        board.get_by_text("Where should we look next?", exact=True).click()
        expect(mine.locator(".cc-poll [aria-pressed=true]")).to_contain_text("Nunavut")
        mine.get_by_role("button", name="Edit", exact=True).click()
        board.locator("#poll-options").fill("Yukon\nNova Scotia\nManitoba")
        board.get_by_role("button", name="Save discussion").click()
        expect(mine.locator(".cc-poll-status")).to_contain_text("Pick an answer.")
        board.once("dialog", lambda d: d.accept())
        board.get_by_role("button", name="Clear preview data").click()
        assert not errors, errors
        assert not writes, writes
        return True
    finally:
        context.close()
        other.close()
