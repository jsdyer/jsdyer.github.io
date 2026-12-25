"""Check project-owned sitemaps and sample their canonical HTML during the network audit."""
from http.client import HTTPException
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import re

from build import RESULT_PATH, RESULT_SEGMENT
from check_payload import read_document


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
            # Give maintainers a specific registry lead only for a valid sibling
            # directory. Foreign, malformed and unregistered URLs still fail.
            relative = url.removeprefix(project_root)
            folder = relative.partition("/")[0] + "/"
            if (url.startswith(project_root) and project_root + folder not in scopes
                    and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*/", folder)
                    and re.fullmatch(rf"(?:{RESULT_SEGMENT}/)+", relative)):
                raise ValueError(f"Unexpected URL in result sitemap: {url}. Verify {folder} and, "
                                 "if it is a published result directory, register it in "
                                 "data/tools.json under result_directory.additional_paths.")
            raise ValueError(f"Unexpected URL in result sitemap: {url}")
    if not has_result:
        raise ValueError("Result sitemap contains no result pages under a configured directory")
    return sorted(urls)


def project_urls(xml, root, use_cases=()):
    """A project map can mix guides, nested directories and standalone HTML."""
    doc = ElementTree.fromstring(xml)
    if doc.tag != NS + "urlset":
        raise ValueError("Expected a project URL set")
    entries = doc.findall(NS + "url")
    if not 2 <= len(entries) <= 50_000 or len(entries) != len(doc):
        raise ValueError("Expected a project home and up to 49,999 other pages")
    urls = set()
    for entry in entries:
        locations = entry.findall(NS + "loc")
        if len(locations) != 1 or len(locations[0]):
            raise ValueError("Each sitemap entry needs one plain URL")
        url = locations[0].text or ""
        if len(url) >= 2048 or (url != root and not (
                url.startswith(root) and re.fullmatch(RESULT_PATH, url[len(root):]))):
            raise ValueError(f"Unexpected URL in project sitemap: {url[:180]}")
        if url in urls:
            raise ValueError(f"Duplicate project URL: {url}")
        urls.add(url)
    missing = {root, *(root + path for path in use_cases)} - urls
    if missing:
        raise ValueError("Missing project URLs: " + ", ".join(sorted(missing)))
    return sorted(urls)


def result_sample(xml, root, directory, use_cases):
    directory_url = root + directory["path"]
    if directory.get("single_page"):
        # Interactive selections share one canonical directory. Check every listed page.
        urls = project_urls(xml, root, [directory["path"], *use_cases])
        if set(urls) != {root, directory_url, *(root + path for path in use_cases)}:
            raise ValueError("Register new pages or switch to a multi-page result directory")
        return urls, set(urls)
    additional_paths = directory.get("additional_paths", ())
    urls = result_urls(xml, directory_url, additional_paths, use_cases)
    scopes = result_prefixes(directory_url, additional_paths)
    pages = [page for page in urls if page not in scopes and any(page.startswith(scope) for scope in scopes)]
    selected = {pages[0], pages[-1], *(directory for directory in (root, *scopes) if directory in urls)}
    for scope in scopes:
        sample = next((page for page in pages if page.startswith(scope)), None)
        if sample:
            selected.add(sample)
    return urls, selected


def audit(tool, check):
    root = ORIGIN + tool["url"]
    url = root + "sitemap.xml"
    try:
        request = Request(url, headers={"User-Agent": "CoolCode catalogue link audit/1.0",
                                        "Accept-Encoding": "gzip"})
        with urlopen(request, timeout=20) as response:
            if response.url != url:
                raise ValueError("Redirected project sitemap")
            xml, _ = read_document(response, 52_428_800)
        use_cases = [case["path"] for case in tool.get("use_cases", [])]
        if tool.get("result_directory"):
            urls, selected = result_sample(xml, root, tool["result_directory"], use_cases)
        else:
            urls = project_urls(xml, root, use_cases)
            selected = {root, urls[1], urls[-1]}
        samples = [check(page, True) for page in sorted(selected)]
        failed = [page["url"] for page in samples if not page["ok"]]
        report = {"url": url, "ok": not failed, "url_count": len(urls), "samples": samples}
        if failed:
            report["error"] = "Check sampled pages: " + ", ".join(failed)
        return report
    except (HTTPException, OSError, ValueError, ElementTree.ParseError) as exc:
        return {"url": url, "ok": False, "error": str(exc)}
