"""Exercise the API explorer without fetching external pages or analytics."""
import json
from playwright.sync_api import expect


def check_catalogue_api(browser, base):
    page = browser.new_page(viewport={"width": 320, "height": 800})
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    try:
        page.goto(base + "/api/")
        search = page.locator("#query")
        expect(search).to_be_enabled()
        expect(page.locator("#record-url")).to_have_text("/api/v1/tools/atip.json")
        assert json.loads(page.locator("#json").inner_text())["id"] == "atip"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        search.fill("zzyyxx-no-such-tool")
        expect(page.locator("#copy")).to_be_disabled()
        expect(page.locator("#destination")).not_to_be_visible()
        search.fill("CanCon Atlas")
        expect(page.locator("#record-url")).to_have_text("/api/v1/tools/cancon-atlas.json")
        expect(page.locator("#destination")).to_have_attribute("href", "https://coolcode.ca/cancon-atlas/")
        page.set_viewport_size({"width": 1250, "height": 840})
        page.locator(".samples").get_by_text("ATIP", exact=True).click()
        page.locator("#records button").nth(1).click()
        assert json.loads(page.locator("#json").inner_text())["id"] != "atip"
        index_requests = [r for r in requests if "/api/v1/" in r]
        assert index_requests == [base + "/api/v1/tools.json"], index_requests
        assert not any("/metrics/" in r or "zzyyxx" in r or "page-views.js" in r for r in requests)
    finally:
        page.close()

    check_webmcp(browser, base)


def check_webmcp(browser, base):
    """Test the public contract with and without an experimental browser API."""
    for mode in ("native", "missing", "denied"):
        page = browser.new_page(viewport={"width": 320, "height": 800})
        requests, errors = [], []
        page.on("request", lambda r: requests.append(r.url))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("""
            const registry = new Map();
            window.testCalls = [];
            const context = {
              async registerTool(t, {signal}) {
                if (MODE === 'denied' && registry.size === 1) throw Error('Denied');
                if (registry.has(t.name)) throw Error('Duplicate tool');
                registry.set(t.name, t);
                signal.addEventListener('abort', () => registry.delete(t.name));
              },
              async getTools() { return [...registry.values()]; },
              async executeTool(t,args) {
                window.testCalls.push(t.name);
                return registry.get(t.name).execute(args);
              }
            };
            Object.defineProperty(document, 'modelContext',
              {value:MODE === 'missing' ? undefined : context});
        """.replace("MODE", json.dumps(mode)))
        try:
            address = base + "/api/#webmcp"
            page.goto(address)
            ready = mode == "native"
            expect(page.locator("#wm-mode")).to_have_text("WebMCP ready · 3 tools" if ready else "Local preview")
            page.locator("#wm-run").click()
            expect(page.locator("#wm-output li")).to_have_count(3)
            trace = page.locator("#wm-json")
            first = json.loads(trace.text_content())
            assert first["request"] == {"name": "search_tools", "arguments": {"query": "ATIP", "limit": 3}}
            assert first["response"]["tools"][0]["id"] == "atip"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.locator("#wm-output li button").first.click()
            expect(page.locator("#wm-output h3")).to_contain_text("ATIP")
            assert json.loads(trace.text_content())["response"]["id"] == "atip"
            page.select_option("#wm-action", "list_categories")
            page.locator("#wm-run").click()
            expect(page.locator("#wm-name")).to_have_text("list_categories")
            groups = json.loads(trace.text_content())["response"]
            assert groups["count"] == sum(c["count"] for c in groups["categories"])
            assert page.evaluate("window.testCalls") == (["search_tools", "get_tool", "list_categories"] if ready else [])
            if ready:
                selected = page.evaluate("""async () => {
                    const calls = await document.modelContext.getTools();
                    if (!calls.every(t => t.annotations.readOnlyHint)) throw Error('Missing hint');
                    const search = calls.find(t => t.name === 'search_tools');
                    for (const args of [{query:' '}, {query:'x',limit:21}, {query:'ATIP',url:'private'}]) {
                        let rejected=false;
                        try { await search.execute(args); } catch { rejected=true; }
                        if (!rejected) throw Error('Invalid arguments accepted');
                    }
                    return search.execute({query:'ATIP',limit:1,access:'browser',offset:1});
                }""")
                assert selected["tools"] == first["response"]["tools"][1:2]
                assert selected["nextOffset"] == 2
            elif mode == "denied":
                assert page.evaluate("document.modelContext.getTools()") == []
            page.select_option("#wm-action", "get_tool")
            page.fill("#wm-id", "missing-tool-for-test")
            page.locator("#wm-run").click()
            expect(page.locator("#wm-trace")).to_be_hidden()
            expect(page.locator("#wm-output")).to_contain_text("No tool with that ID")
            expect(page.locator("#query")).to_be_enabled()
            assert not errors and page.url == address, errors
            assert [r for r in requests if "/api/v1/" in r] == [base + "/api/v1/tools.json"]
            assert not any("/metrics/" in r or "missing-tool-for-test" in r or "/event" in r for r in requests)
        finally:
            page.close()
