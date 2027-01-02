"""Traffic fixtures keep rolling minutes separate from earlier daily totals."""
from csv import DictReader
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect


def weekly_opens_fixture():
    # Nightfinder leads by opens and actions. ATIP leads by distinct action
    # addresses because only two of Nightfinder’s four actions had coverage.
    began = "2026-11-13T00:00:00Z"
    return {
        "from": "2026-11-13", "through": "2026-11-19", "days": 7, "available_from": "2026-11-13",
        "totalViews": 10, "tools": [dict(tool="nightfinder", views=6), dict(tool="atip", views=4)],
        "daily": [dict(day="2026-11-14", views=3), dict(day="2026-11-18", views=5), dict(day="2026-11-19", views=2)],
        "openReports": 0, "experiments": [], "cards": [], "sitePages": [],
        "screening": dict(mode="opens", recorded=12, measured=12, flagged=1, reloads=1, included=10, began=began),
        "interactionsBegan": began, "interactions": [dict(tool="nightfinder", views=5), dict(tool="atip", views=3)],
        "toolEvidence": [dict(tool="nightfinder", recorded=8, screened=8, flagged=1, known=7, opens=6,
                              reloads=1, interactions=5, activeDays=2, busiestDay=3),
                         dict(tool="atip", recorded=4, screened=4, flagged=0, known=4, opens=4,
                              reloads=0, interactions=3, activeDays=2, busiestDay=2)],
        "actionReachBegan": "2026-11-14T00:00:00Z", "weeklyBegan": "2026-11-17T12:00:00Z",
        "dailyActions": [dict(tool="nightfinder", opens=6, measured=4), dict(tool="atip", opens=4, measured=3)],
        "weeklyActionReach": [dict(tool="nightfinder", covered=2, estimate=1), dict(tool="atip", covered=3, estimate=2)],
        "weekViews": [dict(tool="nightfinder", measured=3, estimate=3), dict(tool="atip", measured=4, estimate=2)],
        "compare": True,
        "breakdown": [dict(tool="nightfinder", earlier=0, later=3, peak=3), dict(tool="atip", earlier=0, later=2, peak=2)],
        "burstReview": [dict(tool="nightfinder", held=0, kept=6, estimate=None, actionEstimate=None),
                        dict(tool="atip", held=0, kept=4, estimate=2, actionEstimate=2)],
        "minuteSummary": [dict(tool="nightfinder", active=2, peak=3, five=3), dict(tool="atip", active=4, peak=1, five=1)],
    }


def check_weekly_export(download):
    with download.path().open(encoding="utf-8-sig", newline="") as stream:
        rows = list(DictReader(stream))
    assert [row["Tool ID"] for row in rows] == ["atip", "nightfinder"]
    assert rows[1]["First meaningful actions by action time"] == "4"
    assert rows[1]["Actions covered by weekly IP estimate"] == "2"
    assert rows[1]["Estimated unique IPs with a meaningful action (filtered opens)"] == "1"
    assert rows[1]["Estimated unique IPs"] == "3"
    assert rows[0]["Active minutes"] == "4"
    assert rows[1]["Peak minute views"] == "3"
    assert rows[0]["Busiest five minutes (views)"] == "1"
    assert rows[1]["Outside busiest 5 min (views)"] == "3"


def metrics_fixture(url):
    from hashlib import sha256
    query = parse_qs(urlsplit(url).query)
    if query.get("days") == ["7"] and query.get("traffic") == ["opens"]:
        return weekly_opens_fixture()
    lineup = {"experiment": "test", "variant": "a", "impressions": 4, "clicks": 1}
    payload = {"tools": [{"tool": "nightfinder", "views": 3}, {"tool": "atip", "views": 1},
                         {"tool": "site", "views": 6}], "openReports": 0,
               "sitePages": [{"id": sha256(path.encode()).hexdigest()[:16], "views": n}
                             for path, n in [("/", 3), ("/field-notes/checking-langley-permits/", 2)]],
               # Keep this fixture's initial unfiltered selection and advertise the new breakdowns.
               "totalViews": 10, "availableFilters": ["automation", "reloads"],
               "lifetime": {"views":30,"tools":18,"site":12,"first":"2026-10-01","last":"2026-11-19",
                            "outside":None if "hours" in query else 20,"requestedAt":"2026-11-19T13:15:00Z"},
               "experiments": [lineup], "cards": [dict(lineup, tool="nightfinder")]}
    if "hours" in query:
        hours = int(query["hours"][0])
        if hours in (24, 48):
            payload.update(
                actionReachBegan="2026-11-19T10:30:00.000Z",
                actionReach=[dict(tool="nightfinder", opens=2, measured=0, estimate=0),
                             dict(tool="atip", opens=1, measured=1, estimate=1)],
                toolEvidence=[dict(tool=t["tool"], recorded=t["views"], screened=t["views"], flagged=0,
                                   known=t["views"], opens=t["views"], reloads=0, interactions=1, activeDays=1)
                              for t in payload["tools"] if t["tool"] != "site"])
        if hours == 1:
            payload["sitePages"] = []
            payload["comparison"] = {"from":"2026-11-19T12:16:00.000Z","through":"2026-11-19T13:06:00.000Z",
                                     "trimStart":True,"trimEnd":True,"requests":12842,"sampled":True,
                                     "recorded":9,"screened":9,"clear":6,"opens":5,
                                     "automation":3,"reloads":1,"interactions":2}
            payload["automation"] = dict(measured=4,checked=0,verified=0,declared=2,automated=1,total=2,flagged=1)
            start_minute = int((datetime(2026, 11, 19, 12, 15)-datetime(1970, 1, 1)).total_seconds()//60)
            payload["breadth"] = {"total":1,"measured":4,"bands":[0,1,0,0,0],
                                  "singleTools":2,"singleAudience":1,
                                  "rows":[{"tool":"nightfinder","measured":3,"only":0,"other":1},
                                          {"tool":"atip","measured":1,"only":0,"other":1}]}
            payload.update(reach=[{"tool":"nightfinder","estimate":1,"measured":2},
                                  {"tool":"atip","estimate":1,"measured":1}],
                           compare=True, breakdown=[{"tool":"nightfinder","peak":2,"earlier":2,"later":1,
                                                     "minutes":{str(start_minute):2,str(start_minute+50):1}},
                                                    {"tool":"atip","peak":1,"earlier":0,"later":1}])
        if hours == 2:
            payload["sitePages"].append({"id":"ffffffffffffffff","views":1})
        start = datetime(2026, 11, 19, 13, 15) - timedelta(hours=hours)
        if hours == 48 and query.get("traffic") == ["opens"]:
            # Include the full set of optional columns from the layout regression.
            began = start.isoformat()+".000Z"
            minute = (start-datetime(1970, 1, 1))//timedelta(minutes=1)
            payload.update(
                tools=[dict(tool="robotwatch", views=10)], sitePages=[],
                screening=dict(mode="opens", recorded=12, measured=12, flagged=1, reloads=1, included=10, began=began),
                interactionsBegan=began, interactions=[dict(tool="robotwatch", views=6)],
                reach=[dict(tool="robotwatch", measured=10, estimate=1)],
                actionReach=[dict(tool="robotwatch", opens=2, measured=1, estimate=1)],
                burstReview=[dict(tool="robotwatch", held=0, kept=10, estimate=1, actionEstimate=1)],
                compare=True, breakdown=[dict(tool="robotwatch", earlier=7, later=3, peak=1,
                                              minutes={str(minute + i): 1 for i in (1,4,7,10,50,100,700,1500,2750,2800)})])
            return {**payload, "hours": hours, "from": began, "through": "2026-11-19T13:15:00.000Z",
                    "available_from": began, "hourly": [dict(slot=i, views=n) for i,n in [(0,5),(1,1),(11,1),(25,1),(45,1),(46,1)]]}
        if hours == 4:
            end = int((datetime(2026, 11, 19, 13, 15)-datetime(1970, 1, 1)).total_seconds()//60)
            payload["breakdown"] = [{"tool":t["tool"], "peak":t["views"], "minutes":{str(end-1):t["views"]}}
                                    for t in payload["tools"] if t["tool"] != "site"]
        if hours <= 12:
            minutes = 5 if hours <= 2 else 15
            payload.update(slotMinutes=minutes, intervals=[{"slot": hours*60//minutes-1, "views": 10}])
        return {**payload, "hours": hours, "from": start.isoformat() + ".000Z",
                "through": "2026-11-19T13:15:00.000Z", "available_from": "2026-11-18T18:45:00.000Z",
                "hourly": [{"slot": hours-1, "views": 10}]}
    through = date(2026, 11, 19)
    if query.get("traffic") in (["automation"], ["reloads"]):
        mode = query["traffic"][0]
        measured, included = (9, 8) if mode == "automation" else (5, 1)
        days = int(query["days"][0])
        start = through - timedelta(days=days-1)
        began = through.isoformat()+"T02:00:00.000Z"
        return dict(tools=[dict(tool="nightfinder",views=included)],daily=[dict(day=through.isoformat(),views=included)],
                    totalViews=included,openReports=0,experiments=[],cards=[],sitePages=[],available_from=through.isoformat(),
                    days=days,through=through.isoformat(),**{"from":start.isoformat()},
                    interactionsBegan=began,interactions=[dict(tool="atip",views=1)],
                    screening=dict(mode=mode,measured=measured,recorded=10,included=included,began=began))
    if query.get("traffic") == ["clear"]:
        days = int(query["days"][0])
        start = through - timedelta(days=days-1)
        return dict(tools=[dict(tool="nightfinder",views=1)],daily=[dict(day=through.isoformat(),views=1)],
                    totalViews=1,openReports=0,experiments=[],cards=[],sitePages=[],available_from=through.isoformat(),
                    days=days,through=through.isoformat(),**{"from":start.isoformat()},
                    screening=dict(measured=9,recorded=10,included=1,began=through.isoformat()+"T02:00:00.000Z"))
    if "months" in query:
        assert query == {"months": ["3"]}
        payload["months"] = 3
        start = date(2026, 8, 20)
    else:
        start = through - timedelta(days=int(query["days"][0])-1)
    return {**payload, "days": (through-start).days+1, "from": start.isoformat(), "through": through.isoformat(),
            "botDays": [dict(day=through.isoformat(),family="Googlebot",views=2,verified=1)],
            "audienceDays": [dict(day=through.isoformat(),measured=4,clear=2,canada=None,access=None,canadaAccess=None)],
            "automationDays": [dict(day=through.isoformat(),measured=4,checked=2,verified=1,declared=1,automated=0)],
            "countries": [dict(day=through.isoformat(),code="CA",views=5),dict(day=through.isoformat(),code="other",views=3)],
            "networks": [dict(day=through.isoformat(),code="access",views=7),dict(day=through.isoformat(),code="cloud",views=2)],
            "sources": [{"day":through.isoformat(),"kind":kind,"domain":domain,"views":n}
                        for kind,domain,n in [('external','github.com',3),('other','',2),('unknown','',1),('internal','',2),('reload','',1)]],
            "available_from": "2026-10-01", "daily": [{"day": through.isoformat(), "views": 10}]}


def ai_metrics_fixture(url):
    """Two different AI signals refer to one page load when they arrive together."""
    m = metrics_fixture(url)
    rows = [
        ('2026-11-19', 'chatgpt', 'ref', 1, 1),
        ('2026-11-19', 'chatgpt', 'tag', 1, 0),
        ('2026-11-19', 'chatgpt', 'both', 1, 0),
        ('2026-11-19', 'claude', 'tag', 1, 0),
        ('2026-11-19', '', 'conflict', 1, 0),
        ('2026-11-18', '', 'checked', 0, 0),
        ('2026-11-17', 'chatgpt', 'tag', 1, 0),
        ('2026-11-17', 'chatgpt', 'both', 0, 1),
        ('2026-11-17', 'gemini', 'ref', 1, 0),
    ]
    m['aiSources'] = dict(first='2026-11-17', partial=['2026-11-19'], rows=[
        dict(day=d, service=s, signal=k, opens=n, automated=a)
        for d, s, k, n, a in rows if d >= m['from']])
    # Only Nov 19 meets the original domain threshold. All three tagged-only
    # pageviews stay under Unknown. Neither report changes the raw pageviews.
    m['sources'] = [dict(day=d, kind=k, domain=h, views=n) for d, k, h, n in [
        ('2026-11-19', 'external', 'chatgpt.com', 3),
        ('2026-11-19', 'unknown', '', 2),
        ('2026-11-19', 'other', '', 1),
        ('2026-11-18', 'unknown', '', 1),
        ('2026-11-17', 'unknown', '', 1),
        ('2026-11-17', 'other', '', 2),
    ] if d >= m['from']]
    m['daily'] = [dict(day=d, views=n) for d, n in
                  [('2026-11-17', 3), ('2026-11-18', 1), ('2026-11-19', 6)] if d >= m['from']]
    if m['days'] == 1:
        m.update(tools=[dict(tool='site', views=6)], totalViews=6)
    return m


def check_ai_panel(page, panel):
    """Exercise both private views with identical signals and no query changes."""
    expect(panel).to_be_visible()
    location = page.url
    storage = page.evaluate('JSON.stringify([localStorage,sessionStorage])')
    headline = panel.locator('.ai-head')
    expect(headline).to_contain_text('6 combined')
    expect(headline).to_contain_text('3 (50.0%)')
    expect(panel.locator('.ai-note')).to_contain_text('3 of 7 UTC dates')
    expect(panel.locator('.ai-note')).to_contain_text('1 arrival with conflicting signals')
    expect(panel.locator('tbody th')).to_have_text(['2026-11-19 *', '2026-11-18', '2026-11-17 *'])
    expect(panel.locator('tbody tr').nth(1).locator('td')).to_have_text(['0'] * 4)
    service, mode = panel.get_by_label('AI service'), panel.get_by_label('AI traffic')
    service.select_option('chatgpt')
    expect(panel.locator('.ai-counts b')).to_have_text(['1', '2', '1'])
    expect(headline).to_contain_text('4 combined')
    mode.select_option('automated')
    expect(panel.locator('.ai-counts b')).to_have_text(['1', '0', '1'])
    expect(headline).to_contain_text('2 combined')
    mode.select_option('all')
    expect(panel.locator('.ai-counts b')).to_have_text(['2', '2', '2'])
    expect(headline).to_contain_text('6 combined')
    expect(panel.locator('tbody tr').first.locator('td')).to_have_text(['2', '1', '1', '4'])
    service.select_option('claude')
    expect(headline).to_contain_text('1 (100.0%)')
    service.select_option('perplexity')
    expect(headline).to_contain_text('0 combined')
    expect(headline).not_to_contain_text('%')
    service.select_option('chatgpt')
    panel.locator('summary').press('Enter')
    expect(panel.locator('details')).to_contain_text('utm_source')
    panel.locator('summary').press('Enter')
    original = page.viewport_size
    for width in (320, 390, 1280):
        page.set_viewport_size({'width': width, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert panel.evaluate('p=>p.scrollWidth<=p.clientWidth+1')
        assert panel.locator('.ai-counts div').evaluate_all(
            'items=>items.every(i=>i.scrollWidth<=i.clientWidth+1)')
        # The table can scroll sideways but labels must fit inside their cells.
        assert panel.locator('table th, table td').evaluate_all(
            'cells=>cells.every(c=>c.scrollWidth<=c.clientWidth+1)')
    page.set_viewport_size(original)
    assert page.url == location
    assert page.evaluate('JSON.stringify([localStorage,sessionStorage])') == storage


def check_ranking_display(page, rolling):
    ranking = page.locator(".traffic-ranking")
    order = page.get_by_role("combobox", name="Rank by", exact=True)
    choices = order.locator("option").evaluate_all("items=>items.map(o=>o.value)")
    assert {"kept", "keptIps", "keptActionIps", "actionIps", "actionSignals"}.issubset(choices)
    assert {"activeMinutes", "fiveViews", "peak", "outsidePeak"}.issubset(choices)
    if not rolling:
        assert {"minutePeak", "outsideFive"}.issubset(choices)
        order.select_option("activeMinutes")
        expect(ranking.locator(".minute-summary").first).to_contain_text("4 active min")
        expect(ranking.locator(".pulse-strip")).to_have_count(0)
        order.select_option("minutePeak")
        expect(ranking.locator("tbody tr").first).to_contain_text("Nightfinder")
    order.select_option("actionSignals")
    assert "first action" in ranking.locator(".action-ips").first.evaluate("cell=>cell.firstChild.textContent")
    for key, unit in (("keptActionIps", "action IP"), ("kept", "open"), ("keptIps", "IP")):
        order.select_option(key)
        expect(page.locator(".rank-hint")).to_contain_text("suspicious minutes")
        expect(ranking.locator(".burst-check strong").first).to_contain_text(unit)
    expect(page.locator(".traffic-filters .rank-choice").last.locator("span")).to_have_text("Unique IPs outside suspicious bursts")
    assert ranking.locator("thead th").evaluate_all("cells=>cells.every(h=>h.title && h.title===h.getAttribute('aria-description'))")
    assert ("second half" if rolling else "Yesterday") in ranking.locator("thead th",has_text="Change").get_attribute("title")
    guide = page.get_by_text("How to read this table", exact=True)
    guide.press("Enter")
    expect(page.locator(".rank-glossary dt")).to_have_text(ranking.locator("thead th").all_text_contents())
    expect(page.locator(".rank-glossary")).to_contain_text("five consecutive minutes" if rolling else "busiest UTC day")
    guide.click()
    expect(page.locator(".rank-glossary")).not_to_be_visible()
    original = page.viewport_size
    for width in (1440, 1280, 1230, 1130, 1010, 390, 320):
        page.set_viewport_size({"width": width, "height": 820})
        assert page.locator(".traffic-filters .rank-choice").evaluate_all(
            "boxes=>boxes.every(b=>b.scrollWidth<=b.clientWidth && b.scrollHeight<=b.clientHeight)")
        content, available = ranking.locator(".stats-table-wrap").evaluate(
            "wrap=>[wrap.scrollWidth,wrap.clientWidth]")
        assert content <= available, (width, content, available, rolling)
        if width in (1440, 320):
            labels = ranking.locator(".rank-field:visible")
            assert labels.count() >= ranking.locator("thead th").count()
            assert labels.evaluate_all("buttons=>buttons.every(b=>b.getAttribute('aria-description') && b.scrollWidth <= b.clientWidth + 1)")
            tip = ranking.get_by_role("tooltip")
            last = labels.last
            last.hover()
            expect(tip).to_contain_text("divided by all tool views")
            assert tip.evaluate("t=>t.getBoundingClientRect().left>=0 && t.getBoundingClientRect().right<=innerWidth")
            page.keyboard.press("Escape")
            expect(tip).not_to_be_visible()
            first = labels.first
            first.focus()
            # Compact cards put the tool link and section list before the first number.
            if width==1440:
                page.keyboard.press("Tab")
            else:
                labels.nth(1).press("Enter")
            expect(tip).to_contain_text("One count per page load")
            page.keyboard.press("Escape")
            expect(tip).not_to_be_visible()
            first.click()
            expect(tip).to_contain_text("catalogue")
            page.keyboard.press("Escape")
        if width in (1440, 1130):
            layout = ranking.locator("table").evaluate("t=>getComputedStyle(t).display")
            assert layout == ("table" if width == 1440 else "block"), (width, layout)
        assert ranking.locator("tbody th").first.evaluate("th=>th.clientWidth>=120")
        if rolling:
            assert ranking.locator(".hour-button").evaluate("button=>button.clientHeight<=45 && button.clientWidth>=90")
    page.set_viewport_size(original)


def check_periods(page):
    expect(page.locator(".site-traffic summary")).to_contain_text("The Feed")
    expect(page.get_by_label("Tool subject")).to_be_visible()
    audience = page.locator(".audience-report")
    expect(audience).to_contain_text("Googlebot")
    expect(audience).to_contain_text("2 of 4 measured tool views")
    mode = page.get_by_role("combobox",name="Traffic filter",exact=True)
    for key, label, heading in [("automation", "Automation only", "Flagged views"),
                                ("reloads", "Refreshes only", "Refreshes")]:
        mode.select_option(label=label)
        expect(page.locator("#dd-filter")).to_have_value(key)
        ranking = page.locator(".traffic-ranking")
        expect(ranking.locator("caption")).to_contain_text(label)
        expect(ranking.locator("thead")).to_contain_text(heading)
        expect(ranking.locator("tbody tr")).to_have_count(1)
        expect(ranking.locator("tbody")).to_contain_text("Nightfinder")
        with page.expect_download() as download:
            page.get_by_role("button", name="Download filtered CSV").click()
        assert download.value.suggested_filename.startswith("coolcode-tools-"+key+"-")
        assert label in download.value.path().read_text(encoding="utf-8-sig")
    mode.select_option("clear")
    expect(page.get_by_text("9 of 10 pageviews screened",exact=False)).to_be_visible()
    expect(page.locator(".traffic-ranking tbody tr")).to_have_count(1)
    expect(page.locator(".traffic-ranking caption")).to_contain_text("Detected automation excluded")
    # Daily sitewide sources have their own dates and never change the shared filter.
    menu = page.get_by_role("navigation", name="Traffic reports")
    menu.get_by_text("Referrers", exact=True).click()
    sources = page.locator(".referral-report")
    expect(sources).to_be_visible()
    expect(sources).to_contain_text("github.com")
    expect(page.locator(".source-window")).to_contain_text("Sitewide totals can include bots and refreshes")
    expect(page.locator(".source-window")).to_contain_text("The traffic filter does not apply here")
    expect(page.locator(".source-window a[href='#edge-requests']")).to_be_visible()
    page.get_by_label("Referrer period").select_option("1")
    expect(sources.locator("select")).to_have_count(0)
    page.get_by_label("Referrer period").select_option("7")
    expect(sources.locator("select")).to_be_visible()
    menu.get_by_text("Country map", exact=True).click()
    expect(page.locator(".country-map svg")).to_be_visible()
    expect(page.locator(".country-map")).to_contain_text("Detected automation excluded")
    expect(mode).to_have_value("clear")
    expect(sources).to_be_hidden()
    menu.get_by_text("User agents", exact=True).click()
    expect(page.locator(".agent-report")).to_contain_text("All recorded views")
    # Only a visit to the private tab should fetch archived traffic.
    def archived(route):
        headers={"Access-Control-Allow-Origin":"*", "Access-Control-Allow-Headers":"Authorization"}
        if route.request.method=="OPTIONS":
            route.fulfill(status=204,headers=headers)
            return
        minute=29900000
        item=dict(id="29900000-atip",tool="atip",first=minute,last=minute,views=17,screened=17,
                  flagged=14,estimate=3,unusual=0,peak=17)
        detail=dict(minute=minute,views=17,screened=17,flagged=14,estimate=3,allTools=17,
                    signals=dict(measured=17,checked=0,verified=0,declared=14,automated=0),
                    agents=[dict(label="Googlebot/2",views=14),dict(label="Chrome/152",views=3)],
                    browsers=[],reasons=[],networks=[dict(label="AS852",views=17)],navigation=[],tools=[],errors=[])
        data=(dict(item=item,minutes=[detail]) if "?id=" in route.request.url else
              dict(checked=minute+3,through=minute+1,first=minute-500,gaps=0,next=None,items=[item]))
        route.fulfill(json=data,headers=headers)
    uri="https://collector.test/admin/incidents**"
    page.route(uri,archived)
    menu.get_by_text("Incident archive",exact=True).click()
    archive=page.locator(".incident-archive")
    expect(archive).to_contain_text("Googlebot/2")
    expect(archive).to_contain_text("14 of 17")
    archive.get_by_label("Compare by").select_option("networks")
    expect(archive.locator(".ia-groups")).to_contain_text("AS852")
    expect(archive.get_by_role("button",name="Download incident CSV")).to_be_visible()
    page.unroute(uri,archived)
    menu.get_by_text("What we keep", exact=True).click()
    expect(page.locator(".report-guide")).to_contain_text("48 hours")
    menu.get_by_text("Overview", exact=True).click()
    totals = page.locator("#counter-check")
    expect(totals.get_by_text("4 filtered pageviews since 2026-11-19 UTC", exact=False)).to_be_visible()
    expect(totals.get_by_text("28 recorded pageviews since 2026-10-01 UTC", exact=False)).to_be_visible()
    expect(totals.locator("details")).to_have_count(0)
    expect(audience).to_have_count(0)
    mode.select_option("all")
    expect(audience).to_contain_text("Googlebot")
    signals = page.locator(".traffic-signals")
    expect(signals.locator(".signal-country")).to_contain_text("Canada")
    expect(signals.locator(".signal-country")).to_contain_text("8 of 10")
    expect(signals.locator(".signal-network")).to_contain_text("Broadband or mobile")
    expect(signals.locator(".signal-network")).to_contain_text("9 of 10")
    trend = signals.get_by_role("slider")
    trend.press("Home")
    expect(signals).to_contain_text("No readings")
    trend.press("End")
    expect(signals).to_contain_text("2 of 4 · 50%")
    menu.get_by_text("Referrers", exact=True).click()
    expect(sources).to_contain_text("9 of 10 pageviews covered")
    expect(sources.locator(".referral-coverage")).to_contain_text("1 without a source measurement · 1 measured with an unknown source")
    expect(sources.locator("li").first).to_contain_text("github.com")
    expect(sources.locator("li").first).to_contain_text("60%")
    sources.locator('select').select_option('2026-11-19')
    expect(sources).to_contain_text('Other external sites')
    menu.get_by_text('Overview', exact=True).click()
    chart='Date,Clicks,Impressions,CTR,Position\n'+''.join(
        f'2026-10-{d:02d},'+('10,1000,1%,9' if d<=7 else '6,600,1%,5')+'\n' for d in range(1,15))
    page.get_by_label('Import Chart.csv').set_input_files({'name':'Chart.csv','mimeType':'text/csv','buffer':chart.encode()})
    expect(page.get_by_text("Google Search by week · Pacific dates",exact=True)).to_be_visible()
    daily = page.locator(".traffic-patterns")
    daily.locator("summary").click()
    daily.get_by_label("Views by weekday").select_option("median")
    expect(daily.locator(".pattern-row")).to_have_count(9)
    period = page.get_by_label("Reporting period")
    page.get_by_role("button", name="Show 48-hour IP estimates").click()
    expect(period).to_have_value("48h")
    expect(page.locator(".reach-scope")).to_contain_text("unavailable")
    slider = page.locator(".traffic-trend input")
    slider.press("Home")
    expect(slider).to_have_value("0")
    page.locator(".traffic-trend").get_by_role("button", name="Peak", exact=False).click()
    expect(slider).to_have_value("47")
    for hours in (1, 2, 4, 8, 12):
        period.select_option(f"{hours}h")
        title = "Last 1 hour ·" if hours == 1 else f"Last {hours} hours ·"
        expect(page.locator("#traffic-window")).to_contain_text(title)
        if hours == 1:
            comparison = page.locator(".traffic-comparison")
            expect(comparison).to_be_visible()
            expect(comparison.locator("dt")).to_have_text(["HTTP requests", "All recorded views",
                                                           "Filtered pageviews", "Filtered opens", "First interactions"])
            expect(comparison.locator("dd:first-of-type")).to_have_text(["≈12,842", "9", "6", "5", "2"])
            expect(comparison).to_contain_text("12:16 – 2026-11-19 13:06 UTC")
            expect(comparison).to_contain_text("3 flagged as automation")
            expect(comparison).to_contain_text("1 unflagged refresh")
            expect(comparison.locator("a")).to_have_attribute("href", "#edge-requests")
            expect(signals.locator(".signal-highlights")).to_contain_text("1 of 2 · 50%")
            expect(signals.locator(".signal-highlights")).to_contain_text("3 of 4 · 75%")
            expect(signals).to_contain_text("Cloudflare verification unavailable")
            expect(signals.locator(".signal-country")).to_have_count(0)
            ranking = page.locator(".traffic-ranking")
            expect(page.locator(".reach-scope")).to_contain_text("3 of 4")
            expect(ranking.locator("tbody tr").first).to_contain_text("2 views covered")
            assert ranking.locator("tbody tr").first.locator("td").nth(2).evaluate("td=>td.lastChild.textContent") == "2.0"
            expect(page.locator(".mix-legend strong")).to_have_text(["≈1","≈1","≈2"])
            expect(page.locator(".view-mix")).to_contain_text("2.0 distinct tools per estimated IP")
            expect(ranking.locator(".minute-pulse")).to_contain_text("2 / 60")
            expect(ranking.locator(".pulse-strip i")).to_have_count(12)
            expect(page.locator(".peak-note strong")).to_contain_text("1 of 1 measured")
            page.get_by_role("button", name="Rank outside peak").click()
            expect(page.get_by_label("Rank by")).to_have_value("outsidePeak")
            expect(ranking.locator(".outside-peak")).to_have_text(["1 33.3% of 3","—"])
            page.locator(".traffic-filters select").nth(1).select_option("outsidePeak")
            expect(ranking.locator("tbody tr")).to_have_count(1)
            expect(ranking.locator("tbody tr")).to_contain_text("Nightfinder")
            page.locator(".traffic-filters select").nth(1).select_option("active")
            page.get_by_role("button",name="Rank by total").click()
            expect(page.get_by_role("combobox", name="Rank by",exact=True)).to_have_value("views")
            page.get_by_label("Rank by").select_option("activeMinutes")
            expect(ranking.locator("tbody tr").first).to_contain_text("Nightfinder")
            page.get_by_label("Rank by").select_option("delta")
            expect(ranking.locator("tbody tr").first).to_contain_text("+1")
            page.get_by_label("Rank by").select_option("perIp")
            expect(ranking.locator("tbody tr").first).to_contain_text("Nightfinder")
            hour = page.get_by_role("button", name="Busiest hour for Nightfinder")
            hour.click()
            expect(ranking.locator(".hour-row")).to_contain_text("3 of 3 views (100%)")
            expect(ranking.locator(".hour-row")).to_contain_text("2 of 3 views (66.7%)")
            expect(ranking.get_by_label("Explore Nightfinder by minute")).to_have_value("0")
            hour.click()
            expect(ranking.locator(".hour-row")).to_have_count(0)
            page.get_by_label("Rank by").select_option("views")
            expect(page.locator(".site-traffic summary")).to_contain_text("Page unknown 6")
            expect(page.locator(".site-traffic")).to_contain_text("No page ID saved · 6")
        if hours == 2:
            expect(page.locator(".traffic-comparison")).to_have_count(0)
            expect(page.locator(".site-traffic")).to_contain_text("Page ID saved but missing from the current page list · 1")
            expect(page.locator(".site-traffic")).not_to_contain_text("No page ID saved ·")
        if hours == 4:
            inside = page.locator(".interval-tools")
            inside.locator("summary").click()
            expect(inside).to_contain_text("2 active tools")
            expect(inside).to_contain_text("6 · 60%")
            slider.press("Home")
            expect(inside).to_contain_text("No views recorded")
            slider.press("End")
            expect(inside).to_contain_text("Nightfinder")
        minutes = 5 if hours <= 2 else 15
        page.get_by_text(f"{minutes}-minute pageviews ·", exact=False).click()
        chart = page.get_by_role("table", name=f"{minutes}-minute recorded pageviews")
        expect(chart.locator("tbody tr")).to_have_count(hours*60//minutes)
        expect(chart.locator("tbody tr").last).to_contain_text("10")
    menu.get_by_text("Referrers", exact=True).click()
    expect(sources).to_be_visible()
    expect(sources).to_contain_text("github.com")
    menu.get_by_text("Spikes", exact=True).click()
    expect(period).to_have_value("12h")
    expect(page.locator(".traffic-trend")).to_be_visible()
    menu.get_by_text("Overview", exact=True).click()
    period.select_option("custom")
    amount = page.get_by_role("spinbutton", name="Last", exact=True)
    apply = page.get_by_role("button", name="Apply and refresh")
    amount.fill("49")
    apply.click()
    assert amount.evaluate("input => input.validity.rangeOverflow")
    expect(page.locator("#traffic-window")).to_contain_text("Last 12 hours")
    amount.fill("3")
    amount.press("Enter")
    expect(page.locator("#traffic-window")).to_contain_text("Last 3 hours · 2026-11-19 10:15")
    page.get_by_label("Time unit").select_option("")
    amount.fill("52")
    apply.click()
    expect(page.locator("#traffic-window")).to_contain_text("2026-09-29 through 2026-11-19")
    page.get_by_role("button", name="Rank by IPs with a meaningful action · 48h").click()
    ranking = page.locator(".traffic-ranking")
    expect(page.get_by_label("Rank by")).to_have_value("actionIps")
    expect(ranking.locator(".action-ips").first).to_contain_text("≈1")
    expect(ranking.locator(".action-ips").last).to_contain_text("2 opens covered")
    with page.expect_download() as saved:
        ranking.get_by_role("button", name="Download filtered CSV").click()
    csv = saved.value.path().read_text()
    assert "Estimated unique IPs with a meaningful action" in csv and '"atip"' in csv.splitlines()[1]
    page.get_by_label("Rank by").select_option("views")
    for hours in (24, 48):
        period.select_option(f"{hours}h")
        expect(page.locator("#traffic-window")).to_contain_text(f"full {hours}-hour window")
        expect(page.locator("#traffic-window")).to_contain_text("Partial coverage")
        expect(page.locator("#traffic-window")).to_contain_text(f"2026-11-{18+hours//24} 18:45 UTC")
        expect(page.get_by_role("table", name=f"Recorded tool pageviews · Partial · 18 h 30 min of {hours} h")).to_be_visible()
        page.get_by_text("Hourly pageviews ·", exact=False).click()
        chart = page.get_by_role("table", name="Hourly recorded pageviews")
        expect(chart.locator("tbody tr")).to_have_count(hours)
        assert "—" in chart.locator("tbody tr").first.inner_text()
        assert "18:15 (partial)" in chart.inner_text()
        assert chart.locator("meter").last.evaluate("bar => bar.value") == 10
    page.get_by_role("button", name="Show today (UTC)").click()
    expect(period).to_have_value("1")
    expect(page.locator("#traffic-window")).to_contain_text("Since midnight UTC")
    # At the exact boundary the warning and short-duration caption disappear.
    def full_window(route):
        payload = metrics_fixture(route.request.url)
        payload["available_from"] = payload["from"]
        route.fulfill(json=payload, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization"})
    pattern = "https://collector.test/**stats?hours=24"
    page.route(pattern, full_window)
    period.select_option("24h")
    expect(page.get_by_role("table", name="Recorded tool pageviews · Last 24 hours")).to_be_visible()
    expect(page.locator("#traffic-window")).not_to_contain_text("Partial")
    page.unroute(pattern, full_window)
    period.select_option("3m")
    expect(page.locator("#traffic-window")).to_contain_text("2026-08-20 through 2026-11-19")
    expect(page.locator("#traffic-window")).to_contain_text("Counts begin 2026-10-01")
    page.get_by_text("Daily pageviews ·", exact=False).click()
    chart = page.get_by_role("table", name="Daily recorded pageviews")
    expect(chart.locator("tbody tr")).to_have_count(92)
    assert "—" in chart.locator("tbody tr").first.inner_text()
    assert chart.locator("meter").count() == 50
    period.select_option("7")
    expect(page.locator("#traffic-window")).to_contain_text("2026-11-13 through 2026-11-19")

    mode.select_option("opens")
    expect(page.locator(".traffic-inputs")).to_contain_text("Weekly IP estimates began")
    order = page.get_by_label("Rank by")
    order.select_option("actionIps")
    expect(ranking.locator("tbody tr").first.locator('a[href="/atip/"]')).to_be_visible()
    # One link to the product, then the original count and zero-traffic sections.
    detail = ranking.locator("tbody tr").first.locator("details.tool-sections")
    detail.locator("summary").click()
    expect(detail.locator("li strong")).to_have_text(["4", "0"])
    expect(detail.locator("a")).to_have_attribute("href", "/atip/atippopularity/")
    detail.locator("summary").click()
    expect(ranking.locator(".action-ips").first).to_contain_text("≈2")
    expect(ranking.locator(".action-ips").last).to_contain_text("2 with IP coverage")
    with page.expect_download() as saved:
        ranking.get_by_role("button", name="Download filtered CSV").click()
    check_weekly_export(saved.value)
    for key in ("actionSignals", "estimate"):
        order.select_option(key)
        expect(ranking.locator("tbody tr").first).to_contain_text("Nightfinder")
    check_ranking_display(page, rolling=False)
    order.select_option("outsideFive")
    period.select_option("48h")
    expect(ranking.locator(".hour-button")).to_have_count(1)
    expect(order).to_have_value("outsidePeak")
    check_ranking_display(page, rolling=True)
    order.select_option("peak")
    period.select_option("7")
    expect(page.locator(".traffic-inputs")).to_contain_text("Weekly IP estimates began")
    expect(order).to_have_value("minutePeak")
    order.select_option("views")
    mode.select_option("all")
    expect(ranking.locator(".action-ips")).to_have_count(0)
