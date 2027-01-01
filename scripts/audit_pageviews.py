"""Check public tool counters in Chromium. Intercept reports before delivery."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://coolcode.ca"


def check(browser, tool, url):
    events = []
    context = browser.new_context(service_workers="block")
    page = context.new_page()

    def intercept(route):
        request = route.request
        if urlsplit(request.url).path.endswith("/event") and request.method == "POST":
            events.append((request.url, request.post_data, request.headers.get("content-type", "")))
            route.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*"})
        elif (request.url.startswith(SITE + "/") and request.method == "GET"
              and request.resource_type in {"document", "script", "stylesheet"}):
            route.continue_()
        else:
            route.abort()

    context.route("**/*", intercept)
    try:
        for visit in (1, 2):
            response = page.goto(SITE + url, wait_until="domcontentloaded", timeout=60000) if visit == 1 else page.reload(wait_until="domcontentloaded", timeout=60000)
            if not response or not response.ok:
                return "page failed to load"
            # Allow the separate counter frame to load even on slow connections.
            for _ in range(100):
                if len(events) >= visit:
                    break
                page.wait_for_timeout(200)
            page.wait_for_timeout(350)
            if len(events) != visit:
                return f"expected {visit} report(s), observed {len(events)}"
            endpoint, body, content_type = events[-1]
            if endpoint != "https://coolcode-visitor-api.jeffdyer.workers.dev/event":
                return "unexpected counter destination"
            if urlsplit(endpoint).hostname == "intake.coolcode.ca" and not re.fullmatch(
                    r"text/plain;cc=[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", content_type):
                return "missing direct delivery nonce"
            if json.loads(body or "null") != {"type": "pageview", "tool": tool, "automated": True,
                                              "nav": "navigate" if visit == 1 else "reload",
                                              "via": "unknown" if visit == 1 else "reload",
                                              **({"ai": "none"} if visit == 1 else {})}:
                return "unexpected pageview fields"
        return None
    except (Error, ValueError) as error:
        return str(error).splitlines()[0]
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tools", nargs="+", help="Catalogue IDs of participating tools")
    parser.add_argument("--chromium", help="Optional path to an installed Chromium executable")
    args = parser.parse_args()
    urls = {item["id"]: item["url"] for item in json.loads((ROOT / "data/tools.json").read_text())
            if item.get("url", "").startswith("/")}
    unknown = set(args.tools) - urls.keys()
    if unknown:
        parser.error("Unknown site routes: " + ", ".join(sorted(unknown)))
    failed = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        for tool in dict.fromkeys(args.tools):
            problem = check(browser, tool, urls[tool])
            print(tool, problem or "OK on open and reload", flush=True)
            failed += int(problem is not None)
        browser.close()
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
