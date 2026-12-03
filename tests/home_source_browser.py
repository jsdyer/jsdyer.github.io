"""Check that a reader can follow both levels of evidence on every exhibit's static route."""
from urllib.parse import urlsplit


def check_home_sources(browser, base):
    context = browser.new_context(java_script_enabled=False, viewport={"width": 360, "height": 820})
    try:
        page = context.new_page()
        page.goto(base + "/v2/")
        tabs = page.locator("[data-desk-tab]").evaluate_all("tabs => tabs.map(tab => tab.href)")
        for url in tabs:
            page.goto(url)
            proof = page.locator('[role="tabpanel"]:visible .dd-proof')
            assert proof.is_visible(), url
            assert proof.inner_text().strip(), url
            links = proof.get_by_role("link").all()
            hosts = {urlsplit(a.get_attribute("href")).hostname for a in links if a.is_visible()}
            assert "coolcode.ca" in hosts, ("missing link to tool records", url)
            assert any(h and h != "coolcode.ca" for h in hosts), ("missing link to publisher", url)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), url
    finally:
        context.close()
