"""Check keyboard, deep links, empty lists and the readable offline exchange table."""


def check_exchanges(browser, base):
    path = base + "/facts/try/exchanges/"
    page = browser.new_page(viewport={"width": 320, "height": 800})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        page.goto(path)
        assert page.locator(".ix-cable").count() == 4
        assert page.locator("#ix-a b").inner_text() == "75"
        assert page.locator("#ix-b b").inner_text() == "12"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#ix-presets summary").click()
        page.get_by_role("button", name="Vancouver and Toronto").click()
        assert page.locator("#ix-both b").inner_text() == "42"
        page.locator("#ix-more").click()
        assert page.locator(".ix-cable").count() == 16
        assert page.locator(".ix-cable").nth(8).evaluate("e=>e===document.activeElement")
        page.fill("#ix-search", "as6939")
        page.locator(".ix-cable").press("Enter")
        assert page.locator("#ix-network-6939 li a").count() == 16
        day = page.locator(".ix-rack").get_attribute("data-day")
        assert page.locator("#ix-network-6939 > a").get_attribute("href") == f"/ix-ledger/?network=AS6939&to={day}#network"
        assert "asn=6939" in page.locator("#ix-share").get_attribute("href")
        page.reload()
        assert page.locator("#ix-network-6939").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.select_option("#ix-left", "4530")
        page.select_option("#ix-right", "2798")
        assert "No shared listings" in page.locator("#ix-union").inner_text()
        assert not page.locator(".ix-cable").count()
        assert page.locator('#ix-left option[value="2798"]').evaluate('option => option.disabled')
        page.set_viewport_size({"width": 1200, "height": 800})
        page.goto(path + "?a=24&b=24")
        assert page.locator("#ix-both b").inner_text() == "4"
        page.locator("#ix-presets").evaluate("el => el.open = true")
        page.get_by_role("button", name="Two in Toronto").click()
        assert "397 distinct" in page.locator("#ix-union").inner_text()
        assert not errors, errors
    finally:
        page.close()

    page = browser.new_page(java_script_enabled=False, viewport={"width": 320, "height": 800})
    try:
        page.goto(path)
        assert page.locator("#ix-static li").count() == 4
        page.locator(".ix-notes summary").click()
        assert page.locator("#ix-data tr").count() == 28
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        page.close()
