"""Exercise published tool snapshots and the real bridge without sending traffic."""
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

DIST = Path(os.getenv("TOOL_ACTIVITY_DIST", Path(__file__).resolve().parents[1] / "dist")).resolve()
SAMPLES = Path(os.environ["TOOL_ACTIVITY_SAMPLES"]).resolve()
TOOLS = ["businessbench", "importtrail", "gamblingregulatorwatch", "robotwatch", "domainalmanac", "sharewareshelf"]


def exercise(browser, tool, mode="normal"):
    ctx = browser.new_context(service_workers="block")
    events, errors, misses = [], [], []
    def serve(route):
        req = route.request
        url = urlsplit(req.url)
        if req.method == "POST":
            assert url.path == "/event" and not url.query and not req.header_value("Referer")
            payload = json.loads(req.post_data)
            events.append(payload)
            status = 503 if mode == "failed" and payload["type"] == "pageview" else 204
            return route.fulfill(status=status, headers={"Access-Control-Allow-Origin":"https://coolcode.ca"})
        root = SAMPLES if url.path.startswith("/"+tool+"/") else DIST
        path = root / url.path.lstrip("/")
        if url.path.endswith("/"):
            path /= "index.html"
        if url.hostname == "coolcode.ca" and path.is_file() and root in path.resolve().parents:
            return route.fulfill(path=path)
        misses.append(url.path)
        return route.fulfill(status=404)

    ctx.route("**/*", serve)
    # Only the intercepted, offline positive fixture imitates an ordinary browser.
    if mode != "automated":
        ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false})")
    if mode == "dnt":
        ctx.add_init_script("Object.defineProperty(navigator,'doNotTrack',{get:()=>'1'})")
    if mode == "gpc":
        ctx.add_init_script("Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})")
    page = ctx.new_page()
    page.set_default_timeout(7000)
    page.on("pageerror", lambda exc: errors.append(str(exc)[:130]))
    def choose(selector,value):
        # The browser sends a trusted change on a real keyboard selection.
        field=page.locator(selector)
        field.wait_for(state="visible")
        index=field.evaluate("(el, value)=>Array.from(el.options).findIndex(o=>o.value===value)",value)
        assert index>=0,(selector,value)
        field.evaluate("(el,i)=>{el.selectedIndex=i?i-1:1}",index)
        field.press("ArrowDown" if index else "ArrowUp")
        assert field.input_value()==value
    def marks():
        return [mark for e in events if e["type"] == "tool-activity" for mark in e["marks"]]
    try:
        page.goto("https://coolcode.ca/"+tool+"/")
        page.wait_for_timeout(650)
        assert not marks()
        if tool == "businessbench":
            choose("#region","59")
            page.wait_for_timeout(250)
            choose("#region","35")
            choose("#region","59")
            page.fill("#revenue","85371")
            page.fill("#expenses","23034")
            page.locator("#compare").evaluate("f=>f.requestSubmit()")
            expected = {"region","margin-start","margin-done"}
        elif tool == "importtrail":
            page.click("button[data-aisle=apples]")
            choose("#catalog-filter select[name=sector]","Food and drink")
            expected = {"sector","aisle"}
        elif tool == "gamblingregulatorwatch":
            page.click("#fold-groups")
            page.click("#fold-rows")
            page.click("#fold-groups")
            page.fill("#query","sample-private-term")
            expected = {"grouping","operator"}
        elif tool == "robotwatch":
            page.locator("#cases button.case:not(.study-entry)").first.click()
            page.click("#play")
            page.wait_for_timeout(7400)
            expected = {"case","replay","replay-finished"}
        elif tool == "domainalmanac":
            choose("#period","1m")
            page.click("#metrics button[value=price_avg]")
            expected = {"period","measure"}
        else:
            choose("#speed","53.2")
            page.click("#buddies")
            page.click("#smallDisk")
            expected = {"modem","floppy","queue-preset"}
        page.wait_for_timeout(500)
        assert not errors,errors
        views = [e for e in events if e["type"]=="pageview"]
        if mode in ("dnt","gpc"):
            assert not events
        else:
            assert len(views)==1 and views[0]["tool"]==tool,events
        if mode=="normal":
            assert views[0]["activity"] is True and views[0]["actions"] is True
            assert not any(e["type"] == "tool-action" for e in events)
            assert expected.issubset({m["id"] for m in marks() if m.get("first")}),marks()
            assert sum(1 for e in events if e.get("used"))==1
            assert len({m["id"] for m in marks() if m.get("first")})==sum(bool(m.get("first")) for m in marks())
            choices=[(m["id"],m["choice"]) for m in marks() if "choice" in m]
            assert len(set(choices))==len(choices)
            if tool=="businessbench":
                assert ("region","bc") in choices and ("region","on") in choices
            assert all(v not in json.dumps(events) for v in ["85371","23034","sample-private-term"])
            if os.getenv("ACTIVITY_EVENTS"):
                (Path(os.environ["ACTIVITY_EVENTS"])/(tool+".json")).write_text(json.dumps(events))
        else:
            assert not marks()
        print(tool,mode,"verified",len(views),"pageviews",len(marks()),"activity marks",flush=True)
    except Exception:
        print(tool,mode,"unavailable assets",misses[:14],"browser errors",errors,
              "features",[m["id"] for m in marks()],flush=True)
        raise
    finally:
        ctx.close()


if __name__=="__main__":
    with sync_playwright() as pl:
        browser=pl.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for tool in (sys.argv[1:] or TOOLS):
            exercise(browser,tool)
        if len(sys.argv)==1:
            for mode in ["dnt","gpc","automated","failed"]:
                exercise(browser,"gamblingregulatorwatch",mode)
        browser.close()
