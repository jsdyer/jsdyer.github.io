"""Traffic fixtures keep rolling minutes separate from earlier daily totals."""
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect


def metrics_fixture(url):
    from hashlib import sha256
    query = parse_qs(urlsplit(url).query)
    lineup = {"experiment": "test", "variant": "a", "impressions": 4, "clicks": 1}
    payload = {"tools": [{"tool": "nightfinder", "views": 3}, {"tool": "atip", "views": 1},
                         {"tool": "site", "views": 6}], "openReports": 0,
               "sitePages": [{"id": sha256(path.encode()).hexdigest()[:16], "views": n}
                             for path, n in [("/", 3), ("/field-notes/checking-langley-permits/", 2)]],
               "totalViews": 10,
               "lifetime": {"views":30,"tools":18,"site":12,"first":"2026-10-01","last":"2026-11-19",
                            "outside":None if "hours" in query else 20,"requestedAt":"2026-11-19T13:15:00Z"},
               "experiments": [lineup], "cards": [dict(lineup, tool="nightfinder")]}
    if "hours" in query:
        hours = int(query["hours"][0])
        if hours == 1:
            payload["sitePages"] = []
        if hours == 2:
            payload["sitePages"].append({"id":"ffffffffffffffff","views":1})
        start = datetime(2026, 11, 19, 13, 15) - timedelta(hours=hours)
        if hours <= 12:
            minutes = 5 if hours <= 2 else 15
            payload.update(slotMinutes=minutes, intervals=[{"slot": hours*60//minutes-1, "views": 10}])
        return {**payload, "hours": hours, "from": start.isoformat() + ".000Z",
                "through": "2026-11-19T13:15:00.000Z", "available_from": "2026-11-18T18:45:00.000Z",
                "hourly": [{"slot": hours-1, "views": 10}]}
    through = date(2026, 11, 19)
    if "months" in query:
        assert query == {"months": ["3"]}
        payload["months"] = 3
        start = date(2026, 8, 20)
    else:
        start = through - timedelta(days=int(query["days"][0])-1)
    return {**payload, "days": (through-start).days+1, "from": start.isoformat(), "through": through.isoformat(),
            "available_from": "2026-10-01", "daily": [{"day": through.isoformat(), "views": 10}]}


def check_periods(page):
    expect(page.locator(".site-traffic summary")).to_contain_text("The Feed")
    expect(page.get_by_label("Tool subject")).to_be_visible()
    period = page.get_by_label("Reporting period")
    for hours in (1, 2, 4, 8, 12):
        period.select_option(f"{hours}h")
        title = "Last 1 hour ·" if hours == 1 else f"Last {hours} hours ·"
        expect(page.locator("#traffic-window")).to_contain_text(title)
        if hours == 1:
            expect(page.locator(".site-traffic summary")).to_contain_text("Page unknown 6")
            expect(page.locator(".site-traffic")).to_contain_text("No page ID saved · 6")
        if hours == 2:
            expect(page.locator(".site-traffic")).to_contain_text("Page ID saved but missing from the current page list · 1")
            expect(page.locator(".site-traffic")).not_to_contain_text("No page ID saved ·")
        minutes = 5 if hours <= 2 else 15
        page.get_by_text(f"{minutes}-minute pageviews ·", exact=False).click()
        chart = page.get_by_role("table", name=f"{minutes}-minute recorded pageviews")
        expect(chart.locator("tbody tr")).to_have_count(hours*60//minutes)
        expect(chart.locator("tbody tr").last).to_contain_text("10")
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
