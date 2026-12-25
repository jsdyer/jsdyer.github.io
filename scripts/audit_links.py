#!/usr/bin/env python3
"""Report catalogue destination/source availability separately from publication."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from http.client import HTTPException
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from audit_result_maps import audit as audit_map
from build import data_date_path
from check_payload import decode_body

ROOT = Path(__file__).resolve().parents[1]


class PageHead(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "link" and "canonical" in (attributes.get("rel") or "").lower().split():
            self.canonicals.append(attributes.get("href"))


def check(url, check_canonical=False):
    for attempt in range(2):
        try:
            request = Request(url, headers={"User-Agent": "CoolCode catalogue link audit/1.0",
                                            "Accept-Encoding": "gzip"})
            with urlopen(request, timeout=20) as response:
                if check_canonical:
                    head = PageHead()
                    encoding = response.headers.get("Content-Encoding", "identity")
                    sample = decode_body(response.read(131073), encoding, 131072, sample=True)
                    head.feed(sample[:131072].decode("utf-8", errors="replace"))
                    if response.url != url or head.canonicals != [url]:
                        return {"url": url, "ok": False, "error": "Page resolved to a different URL or canonical"}
                else:
                    response.read(256)
                return {"url": url, "ok": True, "status": response.status, "final_url": response.url}
        except ValueError as exc:
            return {"url": url, "ok": False, "error": str(exc)}
        except (HTTPError, HTTPException, URLError, TimeoutError, OSError) as exc:
            error = str(exc)
            if attempt == 0:
                time.sleep(1)
    return {"url": url, "ok": False, "error": error}


def main():
    tools = json.loads((ROOT / "data/tools.json").read_text())
    urls = sorted({("https://coolcode.ca" + value if value.startswith("/") else value)
                   for tool in tools
                   for value in (tool["url"], tool["source"], tool.get("install_url"), data_date_path(tool),
                                 *(tool["url"] + case["path"] for case in tool.get("use_cases", [])))
                   if value})
    canonical_urls = {"https://coolcode.ca" + tool["url"] + case["path"]
               for tool in tools for case in tool.get("use_cases", [])}
    publishers = [t for t in tools if t.get("result_directory") or t.get("project_sitemap")]
    canonical_urls.update("https://coolcode.ca" + t["url"] for t in publishers if t.get("project_sitemap"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, urls, (url in canonical_urls for url in urls)))
        # Reuse the canonical checks already made for examples and project roots.
        checked = {r["url"]: r for r in results if r["url"] in canonical_urls}

        def sample(url, canonical):
            return checked[url] if url in checked else check(url, canonical)

        results.extend(pool.map(lambda tool: audit_map(tool, sample), publishers))
    report = ROOT / "link-audit.json"
    report.write_text(json.dumps(results, indent=2) + "\n")
    failed = [result for result in results if not result["ok"]]
    print(f"Checked {len(results)} URLs; {len(failed)} need review. See {report.name}.")
    for result in failed:
        print(f"{result['url']}: {result.get('error', 'Result page check failed')}")
    print("403/429/timeouts can be blocking or transient failures; inspect before removing a tool.")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
