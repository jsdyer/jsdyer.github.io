"""Check saved tool landing pages with the real bridge selectors, entirely offline.

Run python3 scripts/audit_action_coverage.py PATH where PATH contains one
<tool-id>.html snapshot for every browser tool and merged route. Snapshot
scripts never execute. A match checks instrumentation, not app startup or use.
"""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from tool_layout import NO_COUNTER


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://offline.invalid"
MODULES = {
    "/metrics/bridge.html", "/metrics/bridge.mjs", "/metrics/referral-site.mjs",
    "/metrics/referral-suffixes.mjs", "/assets/service.mjs",
}


def serve(route):
    url = urlsplit(route.request.url)
    if url.hostname == "offline.invalid" and url.path in MODULES and route.request.method == "GET":
        return route.fulfill(path=ROOT / url.path[1:])
    route.abort()


def audit(snapshots):
    tools = {t["id"]: "browser" for t in json.loads((ROOT / "data/tools.json").read_text())
             if t["access"] == "browser"}
    tools.update({t["id"]: "merged" for t in json.loads((ROOT / "data/unlisted-tools.json").read_text())
                  if t.get("parent")})
    counts = Counter()
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page(service_workers="block")
        page.route("**/*", serve)
        page.goto(ORIGIN + "/metrics/bridge.html")
        page.evaluate("""async () => {
            const {hasActionControl} = await import(document.scripts[0].src);
            window.inspectTool = ([tool, html]) => {
              const doc = new DOMParser().parseFromString(html, 'text/html');
              const counters = [...doc.querySelectorAll('script[src]')].filter(script => {
                const url = new URL(script.getAttribute('src'), 'https://coolcode.ca/' + tool + '/');
                return url.origin === 'https://coolcode.ca' &&
                  ['/assets/tool-metrics.js','/assets/page-views.js'].includes(url.pathname);
              });
              const skipped = doc.querySelector('html[data-coolcode-redirect],meta[name="robots" i][content*="noindex" i],'+
                'meta[http-equiv="refresh" i],meta[name="coolcode-page"]');
              const covered = hasActionControl(doc,tool);
              for(const el of doc.querySelectorAll('[hidden],:disabled,[aria-disabled=true]'))el.remove();
              return [counters.length,Boolean(skipped),covered,hasActionControl(doc,tool)];
            };
        }""")
        for tool, kind in tools.items():
            path = snapshots / (tool + ".html")
            if not path.exists():
                errors.append(tool + " missing snapshot")
                continue
            loaders, skipped, covered, enabled = page.evaluate(
                "args => window.inspectTool(args)", [tool, path.read_text(encoding="utf-8")])
            if tool in NO_COUNTER:
                if loaders or covered:
                    errors.append(tool + " should be excluded")
                else:
                    counts["privacy exclusions"] += 1
            elif loaders != 1 or skipped or not covered:
                errors.append(f"{tool} has {loaders} loaders, skipped={skipped}, control={covered}")
            else:
                counts[kind + " with a supported control"] += 1
                if not enabled:
                    counts["of those, initially hidden or disabled"] += 1
        browser.close()
    print(f"{len(tools)} routes checked")
    for label, count in counts.items():
        print(f"{count} {label}")
    for error in errors:
        print(error)
    return bool(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", type=Path)
    raise SystemExit(audit(parser.parse_args().snapshots))
