"""Check project-owned result sitemaps and sample their canonical HTML during the network audit."""
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import re

from build import RESULT_PATH, RESULT_SEGMENT


ORIGIN = "https://coolcode.ca"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def result_prefixes(directory_url, additional_paths=()):
    project = directory_url.rstrip("/").rsplit("/", 1)[0] + "/"
    if any(not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*/", path) for path in additional_paths):
        raise ValueError("Expected relative result paths inside the same project")
    return (directory_url, *(project + path for path in additional_paths))


def result_urls(xml, prefix, additional_paths=(), use_cases=()):
    root = ElementTree.fromstring(xml)
    if root.tag != NS + "urlset":
        raise ValueError("Expected a result URL set")
    urls = [e.text or "" for e in root.findall(NS + "url/" + NS + "loc")]
    if prefix not in urls or len(set(urls)) != len(urls) or len(urls) < 2:
        raise ValueError("Result sitemap requires a directory and distinct result pages")
    scopes = result_prefixes(prefix, additional_paths)
    project_root = prefix.rstrip("/").rsplit("/", 1)[0] + "/"
    directories = {project_root, *scopes}
    if any(not re.fullmatch(RESULT_PATH, path) for path in use_cases):
        raise ValueError("Expected a relative public use case inside the same project")
    registered = {project_root + path for path in use_cases}
    has_result = False
    for url in urls:
        if url in directories:
            continue
        if any(url.startswith(scope) and re.fullmatch(rf"(?:{RESULT_SEGMENT}/)+", url[len(scope):])
               for scope in scopes):
            has_result = True
        elif url not in registered:
            raise ValueError(f"Unexpected URL in result sitemap: {url}")
    if not has_result:
        raise ValueError("Result sitemap contains no result pages under a configured directory")
    return sorted(urls)


def audit(tool, check):
    root = ORIGIN + tool["url"]
    url = root + "sitemap.xml"
    try:
        request = Request(url, headers={"User-Agent": "CoolCode catalogue link audit/1.0"})
        with urlopen(request, timeout=20) as response:
            xml = response.read(52_428_801)
            if response.url != url or len(xml) > 52_428_800:
                raise ValueError("Redirected or oversized result sitemap")
        directory = tool["result_directory"]
        directory_url = root + directory["path"]
        additional_paths = directory.get("additional_paths", ())
        use_cases = [case["path"] for case in tool.get("use_cases", [])]
        urls = result_urls(xml, directory_url, additional_paths, use_cases)
        scopes = result_prefixes(directory_url, additional_paths)
        pages = [page for page in urls if page not in scopes and any(page.startswith(scope) for scope in scopes)]
        selected = {pages[0], pages[-1], *(directory for directory in (root, *scopes) if directory in urls)}
        for scope in scopes:
            sample = next((page for page in pages if page.startswith(scope)), None)
            if sample:
                selected.add(sample)
        samples = [check(page, True) for page in sorted(selected)]
        return {"url": url, "ok": all(page["ok"] for page in samples), "url_count": len(urls), "samples": samples}
    except (OSError, ValueError, ElementTree.ParseError) as exc:
        return {"url": url, "ok": False, "error": str(exc)}
