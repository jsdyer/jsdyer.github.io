"""Exercise the homepage editor through the authenticated dashboard without public writes."""
from playwright.sync_api import expect


def exercise_homepage(page):
    headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization, Content-Type",
               "Access-Control-Allow-Methods": "GET, POST, OPTIONS"}
    stamp = "2026-12-06T00:00:00Z"
    poll = dict(poll="first", title="Which city?", created=stamp, closed=None,
                options=[dict(id="a", label="Surrey"), dict(id="b", label="Langley")],
                counts=dict(a=3,b=4), manual=dict(a=1,b=0))
    defaults = dict(opening="shopfronts", shortcuts=["copies","oil"], tools=[])
    state = dict(polls=[poll],settings=dict(announcement="",links=[]),v2=defaults)
    actions = []

    def respond(route):
        req = route.request
        if req.method == "OPTIONS":
            route.fulfill(status=204, headers=headers)
            return
        assert req.headers["authorization"] == "Bearer test-credential"
        if req.method == "POST":
            data = req.post_data_json
            actions.append(data["action"])
            if data["action"] == "v2":
                assert data["previous"] == state["v2"]
                if data["v2"]["opening"] == "oil":
                    route.fulfill(status=409, headers=headers, json={})
                    return
                state["v2"] = data["v2"]
            elif data["action"] == "manual":
                assert data["poll"] == "first" and data["previous"] == poll["manual"]
                if data["manual"]["a"] == 99:
                    route.fulfill(status=409, headers=headers, json={})
                    return
                poll["manual"] = data["manual"]
            elif data["action"] == "settings":
                assert data["previous"] == state["settings"]
                state["settings"] = data["settings"]
            elif data["action"] == "start":
                assert data["previous"] == "first" and data["options"] == ["Yes", "No"]
                poll["closed"] = stamp
                state["polls"].insert(0,dict(poll, poll="next", title=data["title"], closed=None,
                    options=[dict(id="a",label="Yes"),dict(id="b",label="No")],
                    counts=dict(a=0,b=0),manual=dict(a=0,b=0)))
            else:
                assert data == {"action":"close","poll":"next"}
                state["polls"][0]["closed"] = stamp
        route.fulfill(headers=headers,json=state)

    page.route("https://collector.test/admin/homepage", respond)
    page.get_by_role("link",name="Homepage & polls").click()
    assert page.url.endswith("#homepage")
    panel = page.locator("#homepage")
    current = panel.locator("#home-current")
    expect(current).to_contain_text("8 total")
    panel.get_by_text("Announcement and pinned links",exact=True).click()
    panel.get_by_label("Announcement (up to 400 characters)").fill("A new map")
    panel.get_by_label("Link 1 title").fill("Games")
    panel.get_by_label("Link 1 destination").fill("//example.org")
    publish = panel.get_by_role("button",name="Publish announcement and links")
    publish.click()
    expect(panel).to_contain_text("Check link 1")
    panel.get_by_label("Link 1 destination").fill("https://funapps.ca/")
    current.get_by_label("Entered by hand for Surrey").fill("5")
    current.get_by_text("Save hand-entered counts").click()
    expect(current).to_contain_text("12 total")
    current.get_by_text("Results to copy").click()
    assert "7 online" in current.locator("textarea").input_value()
    publish.click()
    expect(panel).to_contain_text("Announcement and links published")
    assert state["settings"] == dict(announcement="A new map",links=[dict(title="Games",url="https://funapps.ca/")])
    panel.get_by_text("Start a new poll",exact=True).click()
    panel.get_by_label("Question",exact=True).fill("Add <em>maps</em>?")
    answers = panel.get_by_label("Answers, one per line")
    answers.fill("Yes\nyes")
    start = panel.get_by_text("Publish new poll",exact=True)
    start.click()
    expect(panel).to_contain_text("Enter a question")
    answers.fill("Yes\nNo")
    page.once("dialog",lambda d:d.accept())
    start.click()
    expect(current).to_contain_text("Add <em>maps</em>?")
    assert not current.locator("em").count()
    expect(current).to_contain_text("0 total")
    panel.get_by_text("Past polls (1)",exact=True).click()
    archive = panel.locator("#home-archive")
    archive.locator("summary").first.click()
    old = archive.get_by_label("Entered by hand for Surrey")
    old.fill("99")
    archive.get_by_text("Save hand-entered counts").click()
    expect(archive).to_contain_text("Another edit was saved first")
    expect(old).to_have_value("99")
    old.fill("2")
    archive.get_by_text("Save hand-entered counts").click()
    expect(archive).to_contain_text("9 total")
    page.set_viewport_size({"width":320,"height":850})
    assert panel.evaluate("el=>el.scrollWidth<=el.clientWidth")
    page.set_viewport_size({"width":1280,"height":900})
    page.once("dialog",lambda d:d.accept())
    current.get_by_text("Close voting",exact=True).click()
    expect(current).to_contain_text("Voting is closed")
    expect(panel).to_contain_text("Past polls (2)")
    assert actions == ["manual","settings","start","manual","manual","close"]


    # V2 saves are independent of the shared announcement draft and V1 lineup.
    panel.get_by_label("Announcement (up to 400 characters)").fill("Unpublished note")
    page.get_by_role("link", name="Main homepage", exact=True).click()
    assert page.url.endswith("#main-home")
    v2 = page.locator("#main-home")
    opening = v2.get_by_label("First visual",exact=True)
    expect(opening).to_have_value("shopfronts")
    assert not v2.locator('#v2-tools-0 option[value="switchboard"]').count()
    opening.select_option("orbit")
    assert v2.locator("#v2-opening a").get_attribute("href") == "/orbit/"
    v2.get_by_label("Tool 3",exact=True).select_option("nightfinder")
    assert v2.locator("#v2-tools a:visible").get_attribute("href") == "/nightfinder/"
    v2.get_by_label("Shortcut 1",exact=True).select_option("oil")
    save = v2.get_by_role("button",name="Publish homepage settings")
    save.click()
    expect(v2).to_contain_text("Remove duplicate shortcuts")
    v2.get_by_label("Shortcut 2",exact=True).select_option("copies")
    page.set_viewport_size({"width":320,"height":850})
    assert v2.evaluate("el=>el.scrollWidth<=el.clientWidth")
    save.click()
    expect(v2).to_contain_text("Homepage settings published")
    assert state["v2"] == dict(opening="orbit",shortcuts=["oil","copies"],tools=["nightfinder"])
    expect(v2.get_by_label("Tool 1",exact=True)).to_have_value("nightfinder")
    expect(panel.get_by_label("Announcement (up to 400 characters)")).to_have_value("Unpublished note")
    opening.select_option("oil")
    save.click()
    expect(v2).to_contain_text("Another edit was saved first")
    expect(opening).to_have_value("oil")
    page.once("dialog",lambda d:d.accept())
    v2.get_by_role("button",name="Reload saved homepage settings").click()
    expect(opening).to_have_value("orbit")
    v2.get_by_role("button",name="Load original defaults").click()
    expect(opening).to_have_value("shopfronts")
    assert state["v2"]["opening"] == "orbit"
    save.click()
    expect(v2).to_contain_text("Homepage settings published")
    assert state["v2"] == defaults
    page.set_viewport_size({"width":1280,"height":900})
