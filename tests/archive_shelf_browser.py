"""Check public archive citations and private-file workflows in the built site."""
import json
from pathlib import Path


def check_archive_shelf(browser, base, screenshots):
    page = browser.new_page(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base + "/archive-shelf/")
    page.goto(base + "/archive-shelf/?q=dial-up&issue=2013-09-11")
    assert "0 pages" in page.locator("#summary").inner_text()
    page.get_by_role("button", name="Show 3 matching pages across all issues").click()
    assert page.locator("#results h4 a").count() == 3
    assert "issue=" not in page.url and "q=dial-up" in page.url
    page.go_back()
    assert page.locator("#issue").input_value() == "2013-09-11"
    page.goto(base + "/archive-shelf/")
    issue_count = page.evaluate("archiveIssues.length")
    assert issue_count > 9 and page.locator(".issue-list li").count() == issue_count
    page.locator("#browse").click()
    page.locator("#year").select_option("2001")
    assert page.locator(".issue-list li:visible").count() == 1
    page.get_by_role("button", name="Read pages from 26 July 2001").click()
    assert "issue=2001-07-26" in page.url and "#issues" not in page.url
    assert page.evaluate("document.activeElement.id") == "summary"
    page.reload()
    assert page.locator("#issue").input_value() == "2001-07-26"
    page.go_back()
    assert page.locator("#issues").is_visible()
    page.goto(base + "/archive-shelf/records/reading-room/#home")
    assert page.locator(".reading .compare").count() == 8
    page.locator("#home .compare").click()
    page.set_viewport_size({"width": 360, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_viewport_size({"width": 1280, "height": 900})
    assert "43.5%" in page.locator("#pair article").first.inner_text()
    assert "42.3%" in page.locator("#pair article").last.inner_text()
    page.get_by_label("Second page", exact=True).select_option("2012-09-19.4")
    page.reload()
    assert page.get_by_label("Second page", exact=True).input_value() == "2012-09-19.4"
    page.locator("#close-pair").click()
    page.locator("#subject").select_option("Jobs and education")
    page.fill("#query","employment")
    page.locator("#query").press("Enter")
    page.reload()
    assert page.locator("#subject").input_value() == "Jobs and education"
    page.locator("#distribution summary").click()
    page.locator(".issue-bar").first.click()
    assert page.locator("#issue").input_value()
    page.get_by_role("button",name="Use as first page").first.click()
    assert page.locator("#pair mark").count() > 0
    page.locator("#collection").select_option("local")
    assert page.locator("#reader").is_hidden() and "pair=" not in page.url
    page.goto(base + "/archive-shelf/")
    page.get_by_role("button", name="dial-up", exact=True).click()
    assert page.locator("#summary").inner_text() == '3 pages matching “dial-up”'
    links = page.locator("#results h4 a").all()
    assert [link.get_attribute("href") for link in links] == [
        "issues/the-daily-2001-07-26.pdf#page=2",
        "issues/the-daily-2003-09-23.pdf#page=5",
        "issues/the-daily-2006-08-15.pdf#page=7",
    ]
    page.screenshot(path=str(screenshots / "archive-shelf-desktop.png"), full_page=True)
    with page.expect_download() as download:
        page.locator("#export").click()
    records = json.loads(Path(download.value.path()).read_text())["results"]
    assert len(records) == 3 and records[1]["page"] == 5
    assert records[1]["original_pdf"].endswith("2003-9-23-eng.pdf")
    page.locator("#results summary").first.click()
    assert "Strong growth" in page.locator("details[open] .transcript").inner_text()
    page.select_option("#issue", "2003-09-23")
    page.reload()
    assert page.locator("#results .folio").inner_text() == "Page 5"
    page.set_viewport_size({"width": 360, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=str(screenshots / "archive-shelf-mobile.png"), full_page=True)
    page.locator("#clear").click()
    assert page.locator("#results li").count() == 8
    page.go_back()
    assert page.locator("#query").input_value() == "dial-up"
    page.locator("#browse").click()
    assert page.locator("#issues").is_visible()

    page.goto(base + "/archive-shelf/?q=cat")
    label_hits = page.locator("#summary").inner_text()
    assert int(label_hits.split()[0]) > 65
    total = page.evaluate("archiveIssues.reduce((n,r)=>n+r.pages.length,0)")
    assert f"{total} pages" in page.locator("#scope-note").inner_text()
    page.get_by_role("button", name="Hide catalogue labels").click()
    assert "0 pages matching" in page.locator("#summary").inner_text()
    assert "body=1" in page.url
    page.reload()
    assert page.locator("#skip-catalogue").is_checked()
    page.get_by_role("button", name="Include catalogue labels").click()
    assert page.locator("#summary").inner_text() == label_hits
    page.select_option("#collection", "local")
    assert page.locator("#catalogue-option").is_hidden()
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.locator("#files").set_input_files([
        {"name": "minutes.md", "mimeType": "text/markdown",
         "buffer": b"Welcome\fPrivate orchid meeting minutes\nClosing."},
        {"name": "invalid.txt", "mimeType": "text/plain", "buffer": b"\xff"},
    ])
    page.wait_for_function("document.querySelector('#import-status').textContent.includes('UTF-8')")
    assert page.locator("#results li").count() == 2
    page.locator("#query").fill("private orchid")
    page.locator("#query").press("Enter")
    assert page.locator("#results .folio").inner_text() == "Page 2"
    assert "private" not in page.url
    with page.expect_download() as download:
        page.locator("#export").click()
    result, = json.loads(Path(download.value.path()).read_text())["results"]
    assert result["document"] == "minutes.md" and result["page"] == 2
    assert "original_pdf" not in result
    assert not [url for url in requests if url.startswith(("http://", "https://"))]
    page.locator("#forget").click()
    assert "Choose files" in page.locator(".empty").inner_text()
    page.goto(base + "/archive-shelf/?q=the")
    assert page.locator("#results li").count() == 12
    page.locator("#more").click()
    assert page.locator("#results li").count() == 24

    page.goto(base + "/archive-shelf/")
    page.get_by_role("link", name="What Canadians did online in 2003, by province and territory").click()
    comparison = page.locator("#compared-activities")
    weather = comparison.get_by_role("row", name="Checking the weather")
    assert weather.locator("td").all_text_contents() == ["64.0%", "44.9%", "+19.1"]
    page.get_by_label("First area", exact=True).select_option("sk")
    page.get_by_label("Comparison area", exact=True).select_option("nu")
    page.reload()
    games = comparison.get_by_role("row", name="Playing games with others")
    assert games.locator("td").all_text_contents() == ["14.4%*", "13.0%*", "+1.4"]
    assert games.get_by_role("link", name="Lower reliability estimate").count() == 2
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(base + "/archive-shelf/records/internet-activities-2003/?area=invalid&compare=ca")
    assert page.get_by_label("First area", exact=True).input_value() == "nt"

    without_js = browser.new_context(java_script_enabled=False, viewport={"width": 360, "height": 800})
    static = without_js.new_page()
    static.goto(base + "/archive-shelf/records/reading-room/")
    assert static.locator('.reading a[href*=".pdf#page="]').count() == 16
    assert static.evaluate("document.documentElement.scrollWidth <= innerWidth")
    static.goto(base + "/archive-shelf/records/internet-activities-2003/")
    full = static.locator("#survey-activities")
    assert full.is_visible() and full.locator("tbody td").count() == 13 * 14
    assert static.evaluate("document.documentElement.scrollWidth <= innerWidth")
    without_js.close()
    assert not errors, errors
    page.close()
