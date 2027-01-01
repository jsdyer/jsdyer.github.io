#!/usr/bin/env python3
"""Validate the catalogue and build the static site; Python standard library only."""
import argparse
from collections import Counter
from datetime import date, datetime
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote, urljoin, urlsplit
from xml.etree import ElementTree
from catalogue_api import write_catalogue_api
from community_directory import write_community_directory
from fact_pages import read_collections, write_fact_pages
from home_preview import write_home_preview
import lessons
from news_preview import latest_notes, newest_timestamp
from tool_layout import write_layout, write_finder
from site_pages import write_site_pages
import connections
import crawl_study
import curiosity
import interactive_canada
import visual_gallery
import site_feed
import update_display
import experiences
from measurement import record_owner, unlisted_tools, with_sections, traffic_sections

ROOT = Path(__file__).resolve().parents[1]
DATA_MODES = {
    "snapshot": "Saved dataset", "live": "On-demand lookup", "local": "Local inputs",
    "reference": "Reference collection", "mixed": "Multiple data sources",
    "installed": "Self-hosted data",
}
# Result folders may use a hostname, such as domains/www.wikipedia.org/.
RESULT_SEGMENT = r"[a-z0-9]+(?:(?:-+|\.)[a-z0-9]+)*"
RESULT_PATH = rf"(?:{RESULT_SEGMENT}/)*{RESULT_SEGMENT}(?:/|\.html)"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
# Retain the existing public files, including downloadable examples and tool source.
PUBLIC_PATHS = {"places", "sources", "api", "rackrecipes", "v2", "admin", "report", "metrics", "about", "ask", "assets", "field-notes", "topics", "tools", "favicon.svg", "404.html", "CNAME",
                ".nojekyll", "README.md", "SECURITY.md"}
RESERVED = PUBLIC_PATHS | {"crawl-study", "feed", "connections", "v1", "datasets", "directory", "facts", "results", "data", "templates", "scripts", "tests", "dist", "index.html"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def https_url(value):
    if not nonempty(value) or any(c.isspace() for c in value) or "\\" in value:
        return False
    parsed = urlsplit(value)
    return parsed.scheme == "https" and bool(parsed.hostname) and parsed.username is None and parsed.password is None


def manifest_slug(tool):
    slug = tool.get("id")
    require(isinstance(slug, str) and SLUG.fullmatch(slug)
            and tool.get("source") == f"https://github.com/jsdyer/{slug}"
            and tool.get("url") == f"/{slug}/" and tool.get("hosting") == "project"
            and tool.get("access") == "browser",
            f"{slug}: manifest sync requires a matching jsdyer project repository, browser route and ID")
    return slug


def validate_dataset(tid, dataset):
    require(isinstance(dataset, dict) and {"title"} <= set(dataset) <= {"title", "file", "format", "section"}
            and all(nonempty(value) for value in dataset.values()), f"{tid}: invalid dataset entry")
    require(("file" in dataset) == ("format" in dataset), f"{tid}: dataset file and format must be supplied together")
    require("section" not in dataset or SLUG.fullmatch(dataset["section"]), f"{tid}: invalid dataset section")
    require("file" not in dataset or re.fullmatch(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+", dataset["file"]),
            f"{tid}: dataset file must be a relative download inside the project")


def section_datasets(root, unlisted):
    """Keep a public download discoverable when its tool becomes a section."""
    path = root / "data/merged-datasets.json"
    if not path.is_file():
        return []
    sections = {item["id"]: item for item in unlisted if item.get("parent")}
    rows = []
    for key, entry in json.loads(path.read_text()).items():
        require(key in sections and nonempty(entry.get("detail")), f"Unknown or incomplete dataset section {key}")
        validate_dataset(key, entry.get("dataset"))
        row = sections[key]
        rows.append(dict(title=row["title"], url=f'/{row["parent"]}/{key}/',
                         data_info={"detail": entry["detail"]}, dataset=entry["dataset"]))
    return rows


def validate(categories, tools, root=ROOT):
    require(isinstance(categories, list) and categories, "categories.json must contain a nonempty array")
    require(isinstance(tools, list) and tools, "tools.json must contain a nonempty array")
    icons = set(re.findall(r'\[data-icon="([^"]+)"\]', (root / "assets/coolcode.css").read_text()))
    category_ids = set()
    for category in categories:
        require(isinstance(category, dict), "Each category must be an object")
        require(set(category) == {"id", "title", "icon"}, "Category fields must be id, title and icon")
        cid = category["id"]
        require(isinstance(cid, str) and SLUG.fullmatch(cid), f"Invalid category ID: {cid!r}")
        require(cid not in category_ids, f"Duplicate category ID: {cid}")
        require(nonempty(category["title"]), f"Missing title for {cid}")
        require(isinstance(category["icon"], str) and category["icon"] in icons, f"Unknown icon for {cid}")
        category_ids.add(cid)
    ids, destinations = set(), set()
    required = {"id", "title", "description", "category", "tags", "icon", "url", "source", "hosting", "access", "readme"}
    for tool in tools:
        require(isinstance(tool, dict), "Each tool must be an object")
        require(required <= set(tool) <= required | {"requirements", "install_url", "install_name", "data_date_badge", "data_info", "sync_manifest", "dataset", "task_label", "brand_name", "use_cases", "result_directory", "project_sitemap"}, f"Missing or unknown tool fields: {tool.get('id', '?')}")
        tid = tool["id"]
        require(isinstance(tid, str) and SLUG.fullmatch(tid), f"Invalid tool ID: {tid!r}")
        require(tid not in ids, f"Duplicate tool ID: {tid}")
        ids.add(tid)
        for key in ("title", "description", "category", "icon", "url", "source", "hosting"):
            require(nonempty(tool[key]), f"{tid}: {key} must be a nonempty string")
        require(tool["category"] in category_ids, f"{tid}: unknown category")
        require(tool["icon"] in icons, f"{tid}: unknown icon")
        require(isinstance(tool["tags"], list) and all(nonempty(t) for t in tool["tags"]), f"{tid}: tags must be an array of nonempty strings")
        require(tool["access"] in ("browser", "install"), f"{tid}: access must be browser or install")
        if "sync_manifest" in tool:
            require(type(tool["sync_manifest"]) is bool, f"{tid}: sync_manifest must be a boolean")
            if tool["sync_manifest"]:
                manifest_slug(tool)
        info = tool.get("data_info", {})
        require(isinstance(info, dict) and info.get("mode") in DATA_MODES
                and nonempty(info.get("detail")), f"{tid}: describe the data source and mode")
        for field in ("task_label", "brand_name"):
            if field in tool:
                require(nonempty(tool[field]), f"{tid}: empty {field}")
        if "use_cases" in tool:
            cases = tool["use_cases"]
            require(tool["access"] == "browser" and tool["hosting"] in {"local", "project"}
                    and isinstance(cases, list) and cases, f"{tid}: invalid public use cases")
            paths = set()
            for case in cases:
                require(isinstance(case, dict) and set(case) == {"title", "path"} and nonempty(case["title"])
                        and isinstance(case["path"], str) and re.fullmatch(RESULT_PATH, case["path"])
                        and case["path"] not in paths, f"{tid}: invalid or duplicate public use case")
                paths.add(case["path"])
        if "project_sitemap" in tool:
            require(tool["project_sitemap"] is True and tool["hosting"] == "project"
                    and tool["access"] == "browser", f"{tid}: expected a public project sitemap")
        if "result_directory" in tool:
            directory = tool["result_directory"]
            require(tool["access"] == "browser" and tool["hosting"] == "project"
                    and isinstance(directory, dict)
                    and {"path", "title"} <= set(directory) <= {"path", "title", "additional_paths", "single_page"}
                    and nonempty(directory["title"]) and nonempty(directory["path"])
                    and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*/", directory["path"]),
                    f"{tid}: invalid public result directory")
            if "single_page" in directory:
                require(directory["single_page"] is True and "additional_paths" not in directory,
                        f"{tid}: a single-page directory cannot specify additional result paths")
            if "additional_paths" in directory:
                paths = directory["additional_paths"]
                require(isinstance(paths, list) and paths
                        and all(isinstance(path, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*/", path) for path in paths)
                        and len(set(paths)) == len(paths) and directory["path"] not in paths,
                        f"{tid}: invalid additional result paths")
        if "dataset" in tool:
            dataset = tool["dataset"]
            require(tool["access"] == "browser" and tool["hosting"] in {"local", "project"},
                    f"{tid}: invalid dataset entry")
            validate_dataset(tid, dataset)
        guide = tool["readme"]
        require(isinstance(guide, dict) and set(guide) <= {"note", "lead"} and nonempty(guide.get("note"))
                and ("lead" not in guide or nonempty(guide["lead"])), f"{tid}: import a practical note from the tool README")
        require(guide["note"] not in (tool["description"], info["detail"]), f"{tid}: the README should add detail to the card")
        require(all(nonempty(info[k]) for k in ("cadence", "install_detail") if k in info),
                f"{tid}: empty cadence or installation detail")
        probes = info.get("probes", [])
        require(isinstance(probes, list), f"{tid}: probes must be a list")
        for probe in probes:
            require(isinstance(probe, dict) and https_url(probe.get("url"))
                    and nonempty(probe.get("label")) and isinstance(probe.get("path"), list)
                    and probe["path"], f"{tid}: invalid date source")
            if "end_path" in probe:
                require(isinstance(probe["end_path"], list) and probe["end_path"], f"{tid}: missing coverage end")
            if "precision" in probe:
                require(probe["precision"] == "minute" and "end_path" not in probe, f"{tid}: invalid date precision")
            if "allow_unknown" in probe:
                require(type(probe["allow_unknown"]) is bool, f"{tid}: invalid allow_unknown flag")
            if "count_at" in probe:
                spec = probe["count_at"]
                require(isinstance(spec, dict) and isinstance(spec.get("path"), list) and nonempty(spec.get("unit")),
                        f"{tid}: invalid count source")
                require(spec.get("measure") in (None, "length", "sum"), f"{tid}: invalid count measure")
                if spec.get("measure") == "sum":
                    require(nonempty(spec.get("field")), f"{tid}: missing count field")
        if "data_date_badge" in tool:
            require(isinstance(tool["data_date_badge"], bool), f"{tid}: data_date_badge must be a boolean")
            if tool["data_date_badge"]:
                require(tool["hosting"] == "project" and tool["access"] == "browser",
                        f"{tid}: data_date_badge requires a project-hosted browser tool")
        if tool["access"] == "install" or "install_url" in tool:
            require(nonempty(tool.get("requirements")), f"{tid}: installation requirements must be stated")
        else:
            require("requirements" not in tool, f"{tid}: requirements need an installable version")
        if "install_name" in tool:
            require("install_url" in tool and nonempty(tool["install_name"]),
                    f"{tid}: name the optional install and provide its guide")
        if "install_url" in tool:
            require(tool["access"] == "browser" and https_url(tool["install_url"]), f"{tid}: install_url is an HTTPS guide for a browser tool's optional installable version")
            require(tool["install_url"] != tool["url"], f"{tid}: browser and installation destinations must differ")
        require(https_url(tool["source"]), f"{tid}: source must be an HTTPS URL")
        url = tool["url"]
        require(tool["hosting"] in {"local", "project", "external"}, f"{tid}: invalid hosting")
        if tool["hosting"] in {"local", "project"}:
            require(re.fullmatch(r"/[a-z0-9]+(?:-[a-z0-9]+)*/", url), f"{tid}: use a /tool-slug/ destination")
            directory = url.strip("/")
            require(directory not in RESERVED, f"{tid}: reserved route {url}")
            if tool["hosting"] == "local":
                require((root / directory / "index.html").is_file(), f"{tid}: missing local index.html at {url}")
            else:
                require(not (root / directory).exists(), f"{tid}: project route collides with a local directory")
        else:
            require(https_url(url), f"{tid}: external destination must use HTTPS")
            if urlsplit(url).hostname in {"coolcode.ca", "www.coolcode.ca"}:
                raise ValueError(f"{tid}: use local/project hosting for CoolCode routes")
        canonical = url.rstrip("/").casefold()
        require(canonical not in destinations, f"{tid}: duplicate destination {url}")
        destinations.add(canonical)
    used = Counter(tool["category"] for tool in tools)
    require(all(used[cid] for cid in category_ids), "Remove empty categories or add a tool to them")


def load_catalogue(root=ROOT):
    categories = json.loads((root / "data/categories.json").read_text(encoding="utf-8"))
    tools = json.loads((root / "data/tools.json").read_text(encoding="utf-8"))
    validate(categories, tools, root)
    return categories, tools


def data_date_path(tool):
    if tool.get("data_date_badge"):
        return tool["url"] + "data-date.svg"
    return ""


def data_date_alt(tool):
    for probe in tool["data_info"].get("probes", []):
        if probe["label"] == "Data retrieved" and probe.get("value"):
            return f'{tool["title"]} data retrieved {probe["value"]}'
        if probe["label"] == "Data retrieved" and "value" in probe and probe["value"] is None:
            return f"{tool['title']} retrieval date unrecorded"
    return f'Read the dataset retrieval date for {tool["title"]}'


def data_summary(tool, access):
    info = tool["data_info"]
    if access == "install":
        return DATA_MODES["installed"], info.get("install_detail", info["detail"])
    return DATA_MODES[info["mode"]], info["detail"]


def data_facts(tool, access):
    """Collect the source values once for both the homepage and the README."""
    info = tool["data_info"]
    if access == "install":
        return [], [], []
    dates, counts, notices = [], [], []
    for probe in info.get("probes", []):
        value = probe.get("value")
        if value or probe.get("unavailable") or "value" in probe:
            dates.append((probe["label"], value or ("date unavailable" if probe.get("unavailable") else "unrecorded")))
        if "count" in probe:
            counts.append(f'{probe["count"]:,} {probe["count_at"]["unit"]}')
        elif "count_at" in probe and "value" in probe:
            counts.append(f'Count unavailable ({probe["count_at"]["unit"]})')
        if probe.get("notice") and probe["notice"] not in notices:
            notices.append(probe["notice"])
    if any(p.get("unavailable") and p.get("value") for p in info.get("probes", [])):
        notices.append("Date check unavailable (last verified value shown)")
    return dates, counts, notices


def data_notes(tool, access):
    dates, counts, notices = data_facts(tool, access)
    cadence = tool["data_info"].get("cadence") if access == "browser" else None
    notes = ["Scheduled checks: " + cadence.lower()] if cadence else []
    for label, value in dates:
        if label != "Data retrieved" or not tool.get("data_date_badge") or value == "date unavailable":
            notes.append(f"{label}: {value}")
    return notes + counts + notices


def display_date(value):
    """Keep partial dates and ranges in their original precision."""
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?: (\d{2}:\d{2}) UTC)?", value)
    if not match:
        return escape(value)
    day, clock = match.groups()
    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        return escape(value)
    text = f"{parsed:%b} {parsed.day}, {parsed.year}"
    timestamp = day
    if clock:
        text += f", {clock} UTC"
        timestamp = f"{day}T{clock}Z"
    return f'<time datetime="{timestamp}">{text}</time>'


def render_data(tool, access, *, show_access=False):
    mode, detail = data_summary(tool, access)
    dates, counts, notices = data_facts(tool, access)
    lines = ['<div class="tool-data"><div class="tool-evidence">',
             f'<p class="tool-source"><span class="sr-only">{escape(mode)}. </span>{escape(detail)}</p>']
    facts = []
    if counts:
        facts.append(f'<strong>{escape(counts[0])}</strong>')
    if dates:
        label, value = dates[0]
        label = {"Data retrieved": "Retrieved", "Snapshot generated": "Snapshot built"}.get(label, label)
        facts.append(f'<span>{escape(label)} {display_date(value)}</span>')
    if facts:
        lines.append('<div class="tool-dates">' + ''.join(facts) + '</div>')
    lines.extend(f'<p class="tool-notice">{escape(notice)}</p>' for notice in notices)
    lines.append('</div>')

    cadence = tool["data_info"].get("cadence") if access == "browser" else None
    badge = data_date_path(tool) if access == "browser" else ""
    has_details = cadence or badge or len(dates) > 1 or len(counts) > 1
    if show_access or has_details:
        lines.append('<div class="tool-foot">')
        if show_access:
            label = "Use in browser" if access == "browser" else "Installation required"
            lines.append(f'<span class="tool-mode tool-mode-{access}">{label}</span>')
        if has_details:
            lines.append(f'<details class="tool-details"><summary>Data details<span class="sr-only"> for {escape(tool["title"])}</span></summary>')
            rows = [(escape(label), display_date(value)) for label, value in dates[1:]]
            rows.extend(("Count", escape(count)) for count in counts[1:])
            if cadence:
                rows.append(("Scheduled checks", escape(cadence)))
            if badge:
                url = escape(badge, quote=True)
                rows.append(("Tool’s date badge", f'<a class="tool-data-date" href="{url}">'
                             f'<img src="{url}" alt="{escape(data_date_alt(tool), quote=True)}" loading="lazy"></a>'))
            lines.append('<dl>' + ''.join(f'<div><dt>{label}</dt><dd>{value}</dd></div>' for label, value in rows) + '</dl></details>')
        lines.append('</div>')
    if show_access and access == "install":
        lines.append(f'<span class="tool-requirements">{escape(tool["requirements"])}</span>')
    return ''.join(lines) + '</div>'


def use_case_links(tool):
    cases = list(tool.get("use_cases", []))
    if tool.get("result_directory"):
        cases.insert(0, tool["result_directory"])
    if not cases:
        return ""
    links = [f'<a href="{escape(tool["url"] + case["path"], quote=True)}">{escape(case["title"])}</a>'
             for case in cases]
    return '<div class="use-case-links">' + ' · '.join(links) + '</div>'


def source_check_time(cron):
    """Describe the source-check schedules used by result collections."""
    repeating = re.fullmatch(r"(\d{1,2}) \*(?:/(\d{1,2}))? \* \* \*", cron)
    if repeating:
        minute = int(repeating[1])
        step = int(repeating[2] or 1)
        if minute > 59 or step < 1 or step > 23:
            return None
        if step == 1:
            return f"Hourly at :{minute:02d} UTC"
        hours = ", ".join(f"{hour:02d}:{minute:02d}" for hour in range(0, 24, step))
        return f"Daily at {hours} UTC"
    match = re.fullmatch(r"(\d{1,2}) (\d{1,2}) (\*|\d{1,2}(?:,\d{1,2})*) \* (\*|[0-6])", cron)
    if not match:
        return None
    minute, hour, day, weekday = match.groups()
    if int(hour) > 23 or int(minute) > 59:
        return None
    if day == "*":
        days = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
        period = "Daily" if weekday == "*" else "Each " + days[int(weekday)]
    elif weekday == "*":
        dates = sorted({int(part) for part in day.split(",")})
        if dates[0] < 1 or dates[-1] > 31:
            return None
        if len(dates) == 1:
            period = f"Day {dates[0]} of each month"
        else:
            first_dates = ", ".join(str(value) for value in dates[:-1])
            period = f"Days {first_dates} and {dates[-1]} of each month"
    else:
        return None
    return f"{period} at {int(hour):02d}:{int(minute):02d} UTC"


def render_result_schedules(tools, repositories):
    operations = {item["repo"]: item for item in repositories}
    rows = []
    for tool in sorted(tools, key=lambda t: t["title"].casefold()):
        directory = tool.get("result_directory")
        if not directory:
            continue
        repo = operations.get(tool["source"].removeprefix("https://github.com/"), {})
        links = []
        for workflow in repo.get("workflows", []):
            for cron in workflow.get("crons", []):
                label = source_check_time(cron) or tool["data_info"].get("cadence", "See schedule")
                url = f'{tool["source"]}/blob/{repo["branch"]}/.github/workflows/{workflow["workflow"]}'
                links.append(f'<a href="{escape(url, quote=True)}">{escape(label)}</a>')
        when = ", ".join(links) or escape(tool["data_info"].get("cadence", "See collection"))
        path = escape(tool["url"] + directory["path"], quote=True)
        rows.append(f'<tr><th scope="row"><a href="{path}">{escape(tool["title"])}</a></th><td>{when}</td></tr>')
    return ('<table><thead><tr><th scope="col">Collection</th><th scope="col">Scheduled source check</th>'
            '</tr></thead><tbody>' + "".join(rows) + '</tbody></table>')


def render_entry(tool, access, changes=None, related=()):
    code, _ = update_display.stamps(tool, changes or {})
    stamp = update_display.stamp_link(tool["id"], [code])
    tags = escape(" ".join([tool["id"], *tool["tags"]]), quote=True)
    icon, title, description, tid = (escape(tool[key], quote=True) for key in ("icon", "title", "description", "id"))
    destination = tool.get("install_url", tool["url"]) if access == "install" else tool["url"]
    url = escape(destination, quote=True)
    label = escape(tool.get("task_label", tool["title"]))
    if access == "install" and tool.get("install_name"):
        label = escape(tool["install_name"])
    brand_name = escape(tool.get("brand_name", tool["title"]))
    brand = f'<small class="tool-brand">{brand_name}</small>' if label != brand_name else ""
    cases = use_case_links(tool) if access == "browser" else ""
    if access == "browser" and tid in interactive_canada.PLAY_LABELS:
        play = escape(interactive_canada.PLAY_LABELS[tid])
        cases = f'<p class="use-case-links"><a href="{url}#play">Play · {play}</a></p>' + cases
    listed = {tool["url"] + case["path"] for case in tool.get("use_cases", [])}
    cases += "".join(f'<p><a href="{escape(link["href"])}">{escape(link["label"])}</a></p>'
                     for link in related if link["href"] not in listed)
    arrow = "↗" if destination.startswith("https:") else "→"
    anchor = f' id="{tid}"' if access == "install" else ""
    return (f'                <li data-tool data-tool-id="{tid}" data-access="{access}" data-keywords="{tags}"{anchor}>'
            f'<span class="tool-icon" data-icon="{icon}" aria-hidden="true"></span><div class="tool-entry">'
            f'<a href="{url}"><span>{label}</span><span aria-hidden="true">{arrow}</span></a>{brand}'
            f'<p>{description}</p>{stamp}{cases}{render_data(tool, access, show_access=True)}</div></li>')


def validate_featured(config, tools):
    require(isinstance(config, dict) and set(config) == {"mode", "experiment", "a", "b"},
            "featured.json requires mode, experiment, a and b")
    require(config["mode"] in ("fixed", "ab"), "Featured mode must be fixed or ab")
    experiment = config["experiment"]
    require(isinstance(experiment, str) and len(experiment) <= 48 and SLUG.fullmatch(experiment),
            "Featured experiment must be a lowercase slug up to 48 characters")
    browser_ids = {tool["id"] for tool in tools if tool["access"] == "browser"}
    for variant in ("a", "b"):
        ids = config[variant]
        require(isinstance(ids, list) and len(ids) == 4
                and all(isinstance(tid, str) and tid in browser_ids for tid in ids)
                and len(set(ids)) == 4, f"Featured lineup {variant} requires four distinct browser tool IDs")
    require(config["mode"] != "ab" or config["a"] != config["b"],
            "A/B mode requires two different featured lineups")


def render_featured(config, categories, tools):
    validate_featured(config, tools)
    by_id = {tool["id"]: tool for tool in tools}
    category_titles = {category["id"]: category["title"] for category in categories}

    def cards(ids):
        parts = []
        for tid in ids:
            tool = by_id[tid]
            title = escape(tool.get("task_label", tool["title"]))
            category = escape(category_titles[tool["category"]])
            url = escape(tool["url"], quote=True)
            parts.append(
                f'<article class="card" data-featured-card="{tid}">'
                f'<div class="cover" data-featured-category="{tool["category"]}" aria-hidden="true">'
                f'<span class="tool-icon" data-icon="{tool["icon"]}"></span></div>'
                f'<div class="card-body"><p class="category">{category}</p><h3>{title}</h3>'
                f'<p>{escape(tool["description"])}</p>{render_data(tool, "browser")}'
                f'<a class="guide" data-featured-tool="{tid}" href="{url}">Open {title} '
                f'<span aria-hidden="true">→</span></a></div></article>'
            )
        return "\n".join(parts)

    grid = (f'<div class="catalogue" data-featured-grid data-mode="{config["mode"]}" '
            f'data-experiment="{config["experiment"]}" data-variant="a">\n{cards(config["a"])}\n</div>')
    if config["mode"] == "ab":
        grid += '\n<template id="featured-lineup-b">\n' + cards(config["b"]) + '\n</template>'
    return grid


def render(categories, tools, template, *, featured=None, root=ROOT):
    changes = update_display.load_changes(root)
    template = template.replace('{{LAST_UPDATE}}', update_display.home_stamp(changes, tools))
    template = template.replace("{{CHRISTMAS_STRIP}}", (root / "templates/christmas-strip.html").read_text(encoding="utf-8"))
    if featured is None:
        featured = json.loads((root / "data/featured.json").read_text(encoding="utf-8"))
    browser_tools = [tool for tool in tools if tool["access"] == "browser"]
    install_tools = [tool for tool in tools if tool["access"] == "install" or "install_url" in tool]
    related = connections.related(root)
    nav = ["            <ul>"]
    groups = []
    for category in categories:
        entries = [tool for tool in browser_tools if tool["category"] == category["id"]]
        if not entries:
            continue
        cid, title, icon = (escape(category[key], quote=True) for key in ("id", "title", "icon"))
        nav.append(f'              <li><a href="#{cid}" data-group-link="{cid}">{title}</a></li>')
        groups.extend([
            f'            <section class="tool-group" id="{cid}" aria-labelledby="{cid}-heading" data-tool-group>',
            f'              <h3 id="{cid}-heading"><span class="tool-icon" data-icon="{icon}" aria-hidden="true"></span><span>{title}</span></h3>',
            '              <ul>',
        ])
        groups.extend(render_entry(tool, "browser", changes, related.get(tool["id"], ())) for tool in entries)
        groups.extend(['              </ul>', '            </section>'])
    nav.append("            </ul>")
    replacements = {"{{CATEGORY_NAV}}": "\n".join(nav), "{{TOOL_GROUPS}}": "\n".join(groups),
                    "{{INSTALL_TOOLS}}": "\n".join(render_entry(tool, "install", changes) for tool in install_tools),
                    "{{BROWSER_COUNT}}": str(len(browser_tools)), "{{INSTALL_COUNT}}": str(len(install_tools))}
    template = template.replace("{{LATEST_NOTES}}", latest_notes(root))
    replacements["{{FEATURED_GRID}}"] = render_featured(featured, categories, tools)
    template = template.replace("{{TOOL_TOTAL}}", str(len(tools)))
    for token, value in replacements.items():
        require(template.count(token) == 1, f"Template must contain {token} exactly once")
        template = template.replace(token, value)
    return template


def source_registry(tools):
    """Reuse reviewed public evidence fields. Private monitoring stays in admin."""
    records = []
    for tool in tools:
        info = tool.get("data_info", {})
        if tool["access"] != "browser" or not info.get("probes"):
            continue
        probes = []
        for probe in info["probes"]:
            require(probe["url"].startswith("https://coolcode.ca/"), "Unexpected evidence origin")
            fields = {k: probe[k] for k in ("label", "url", "value", "end_value", "count", "notice", "unavailable") if k in probe}
            fields["unit"] = probe.get("count_at", {}).get("unit", "")
            probes.append(fields)
        records.append(dict(id=tool["id"], title=tool["title"], url=tool["url"],
                            detail=info.get("detail", ""), probes=probes))
    return sorted(records, key=lambda row: row["title"].casefold())


def render_datasets(template, tools):
    entries = []
    for tool in sorted((t for t in tools if "dataset" in t), key=lambda t: t["dataset"]["title"]):
        data = tool["dataset"]
        landing = escape(tool["url"] + ("#" + data["section"] if "section" in data else ""), quote=True)
        title = escape(data["title"])
        if "file" in data:
            download = escape(tool["url"] + data["file"], quote=True)
            download_link = f' · <a href="{download}">Download {escape(data["format"])}</a>'
        else:
            download_link = f' · <a href="{landing}">Source files and download formats</a>'
        entries.append(
            f'<section><h2><a href="{landing}">{title}</a></h2>'
            f'<p>{escape(tool["data_info"]["detail"])}</p>'
            f'<p><a href="{landing}">Explore in {escape(tool["title"])}</a>'
            f'{download_link}</p></section>'
        )
    return template.replace("{{DATASET_ENTRIES}}", "\n".join(entries))


def topic_schema(route, title, intro, links):
    """Use the same labels and final destinations as the visible guide headings."""
    origin = "https://coolcode.ca"
    trail = [("CoolCode", "/"), ("Topics", "/topics/")]
    if route != "/topics/":
        trail.append((title, route))
    schema = {
        "@context": "https://schema.org", "@type": "CollectionPage", "url": origin + route,
        "name": title, "description": intro, "inLanguage": "en-CA",
        "isPartOf": {"@id": origin + "/#website"},
        "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": origin + path}
            for i, (name, path) in enumerate(trail, 1)
        ]},
        "mainEntity": {"@type": "ItemList", "numberOfItems": len(links), "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "url": urljoin(origin + route, href)}
            for i, (name, href) in enumerate(links, 1)
        ]},
    }
    return json.dumps(schema, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")


def quiz_round(item, destination, number, key):
    info = item["round"]
    choices, answer = info["choices"], info["answer"]
    require(len(set(choices)) == len(choices) >= 2 and 0 <= answer < len(choices)
            and all(nonempty(choice) for choice in choices), "Check quiz choices")
    require(info["url"].startswith("https://"), "Use the public quiz source URL")
    options = "".join(f'<li>{escape(choice)}</li>' for choice in choices)
    return (f'<section class="round" data-tool="{key}" data-answer="{answer}" aria-labelledby="question-{number}">'
            f'<div class="scene"><svg aria-hidden="true" viewBox="0 0 240 160"><use href="#scene-{key}"/></svg></div>'
            f'<div class="question"><span class="category">{(number-1) % 4 + 1:02d} · {escape(info["category"])}</span>'
            f'<h2 id="question-{number}" tabindex="-1">{escape(item["label"])}</h2>'
            f'<ol class="choices">{options}</ol><details><summary>Check the answer</summary>'
            f'<div class="reveal"><strong>{escape(choices[answer])}</strong><p>{escape(item["help"])}</p>'
            f'<a class="explore" href="{escape(destination, quote=True)}" target="_blank" rel="noopener">'
            f'{escape(info["link"])} ↗</a><small>{escape(info["source"])} · '
            f'<a href="{escape(info["url"], quote=True)}">{escape(info["download"])}</a></small></div>'
            '</details></div></section>')


def write_topics(stage, tools, root):
    tools = with_sections(tools)
    topics = json.loads((root / "data/topics.json").read_text(encoding="utf-8"))
    activities = {e["id"]: e for e in experiences.read(root)}
    previews = {}
    if any("preview" in t for topic in topics.values() for t in topic["tasks"]):
        gallery = json.loads((root / "data/visual-gallery.json").read_text(encoding="utf-8"))
        previews = {card["id"]: card for card in gallery["cards"]}
        visual_gallery.guided_examples(topics, previews, tools)
    template = (root / "templates/topic.html").read_text(encoding="utf-8")
    by_id = {tool["id"]: tool for tool in tools}
    collections = read_collections(root) if any("fact" in task for topic in topics.values() for task in topic["tasks"]) else {}
    facts = {row["id"]: row for rows in collections.values() for row in rows}
    pairs = {row["id"]: row for row in connections.handoffs(root, tools)}
    shared_guides = [(guide, {url.strip("/") for _, url in guide["tools"]})
                     for guide in connections.guides(root)]
    for slug, topic in topics.items():
        require(SLUG.fullmatch(slug) and nonempty(topic["title"]) and nonempty(topic["intro"]),
                "Invalid topic definition")
        entries = []
        links = []
        examples = {}
        for task in topic["tasks"]:
            examples.setdefault(task["tool"], set()).add(task.get("example"))
        participants = set(examples)
        shown = set()
        linked = set()
        for item in topic["tasks"]:
            tool = by_id.get(item["tool"])
            require(tool and tool["access"] == "browser", f"{slug}: topic refers to unknown browser tool")
            destination = tool["url"]
            if "example" in item:
                require("record" not in item and item["example"] in {c["path"] for c in tool.get("use_cases", [])},
                        f"{slug}: register the public example for {tool['id']} first")
                destination += item["example"]
            if "record" in item:
                record = item["record"]
                require("result_directory" in tool and isinstance(record, str)
                        and all(SLUG.fullmatch(part) for part in record.split("/")),
                        f"{slug}: expected a record path inside the result collection for {tool['id']}")
                destination += tool["result_directory"]["path"] + record + "/"
            if "selection" in item:
                # Keep interactive selections on the existing canonical tool page.
                selection = item["selection"]
                require(isinstance(selection, str) and re.fullmatch(r"[?#][a-zA-Z0-9_=&+.,#:~-]+", selection),
                        f"{slug}: invalid preset for {tool['id']}")
                destination += selection
            reading = ""
            if "field_note" in item:
                note = item["field_note"]
                require(isinstance(note, dict) and set(note) == {"slug", "label"}
                        and isinstance(note["slug"], str) and SLUG.fullmatch(note["slug"])
                        and nonempty(note["label"]), f"{slug}: invalid field note link")
                require((root / "field-notes" / note["slug"] / "index.html").is_file(),
                        f"{slug}: field note {note['slug']} is missing")
                reading = f'<p><a href="/field-notes/{note["slug"]}/">{escape(note["label"])}</a></p>'
            if "fact" in item:
                row = facts.get(item["fact"])
                require(row and urlsplit(row["record"]).path.startswith("/" + tool["id"] + "/"),
                        f"{slug}: choose a reviewed fact from {tool['id']}")
                reading += (f'<details class="topic-question"><summary>{escape(row["question"])}</summary>'
                            f'<p><strong>{escape(row["answer"])}</strong></p><p>{escape(row["fact"])}</p>'
                            f'<a href="{row["permalink"]}">Check the evidence</a> · '
                            f'<a href="/facts/quiz/?topic={row["topicSlug"]}">Try the quiz</a></details>')
                reading += curiosity.related(row["topicSlug"])
            # Offer the shared explorer once when the topic covers both sides.
            for guide, members in shared_guides:
                href = guide["href"]
                if tool["id"] in members and members <= participants and href not in linked:
                    reading += f'<p><a href="{escape(href)}">{escape(guide["question"])}</a></p>'
                    linked.add(href)
            more = ""
            if tool["id"] not in shown and slug not in {"christmas-in-canada", "is-it-worth-it"}:
                remaining = [c for c in tool.get("use_cases", []) if c["path"] not in examples[tool["id"]]]
                more = use_case_links(dict(tool, use_cases=remaining))
                shown.add(tool["id"])
            anchor = illustration = ""
            if "preview" in item:
                card = previews[item["preview"]]
                anchor = f' id="try-{escape(card["id"])}"'
                illustration = visual_gallery.topic_preview(card)
                if destination == tool["url"]:
                    destination = card["href"]
            links.append((item["label"], destination))
            if slug == "canadian-data-quiz":
                entries.append(quiz_round(item, destination, len(links), record_owner(root, tools, destination)))
                continue
            entries.append(f'<section{anchor}><h2><a href="{escape(destination, quote=True)}">{escape(item["label"])}</a></h2>'
                           f'<p>{escape(item["help"])}</p>{illustration}{reading}{more}</section>')
        route = f"/topics/{slug}/"
        layout = template
        if slug == "what-happened-to-old-websites":
            layout = (root / "templates/old-web.html").read_text(encoding="utf-8")
            names = {key: by_id[key]["title"] for key in sorted(participants)}
            # Keep the original labels in search results, filters and saved clippings.
            for entry in unlisted_tools(root, tools):
                parent = entry.get("parent")
                if parent in participants and any(
                        item["tool"] == parent and item.get("example") == entry["id"] + "/"
                        for item in topic["tasks"]):
                    names[entry["id"]] = entry["title"].removesuffix(" · " + names[parent])
            safe_names = json.dumps(names, ensure_ascii=False).replace("<", "\\u003c")
            layout = layout.replace("{{TOOL_NAMES}}", safe_names).replace("{{QUESTION_COUNT}}", str(len(entries)))
        if slug == "canadian-data-quiz":
            sets = topic["sets"]
            require(len(sets) >= 2 and len(entries) == len(sets)*4 and all(nonempty(label) for label in sets),
                    "Each quiz set needs a name and four questions")
            buttons = [f'<button type="button" data-set="{i}">Set {i} <span>{escape(label)}</span></button>'
                       for i, label in enumerate(sets, 1)]
            layout = (root / "templates/quiz-night.html").read_text(encoding="utf-8")
            layout = layout.replace("{{SET_BUTTONS}}", "\n    ".join(buttons))
        if slug == "is-it-worth-it":
            layout = (root / "templates/worth-it.html").read_text(encoding="utf-8")
        if slug == "christmas-in-canada":
            layout = (root / "templates/christmas.html").read_text(encoding="utf-8")
            tags = (root / "templates/christmas-tags.html").read_text(encoding="utf-8")
            layout = layout.replace("{{GIFT_TAGS}}", tags)
        content = layout.replace("{{TITLE}}", escape(topic["title"])).replace("{{INTRO}}", escape(topic["intro"], quote=True))
        content = content.replace("{{ROUTE}}", route).replace("{{TASKS}}", "\n".join(entries))
        selected = topic.get("experiences", [])
        require(len(selected) == len(set(selected)) and set(selected) <= activities.keys(),
                f"{slug}: use distinct, registered Explore activities")
        intro_links = experiences.guide_links([activities[k] for k in selected])
        if "handoff" in topic:
            pair = pairs.get(topic["handoff"])
            require(pair and {pair["from_id"], pair["to_id"]} <= participants
                    and layout == template, f"{slug}: select a connection between two tools in this guide")
            intro_links += connections.guide_pair(pair)
        content = content.replace("{{ACTIVITIES}}", intro_links)
        content = content.replace("{{TOPIC_SCHEMA}}", topic_schema(route, topic["title"], topic["intro"], links))
        directory = stage / route.strip("/")
        directory.mkdir(parents=True)
        (directory / "index.html").write_text(content, encoding="utf-8")

    # Give every guide a crawlable parent, including the standalone visual gallery.
    guides = [("visual-data-tools", {"title": "Visual data tools", "intro": "Choose a chart, map or interactive model by preview. Search by subject or open a surprise example."})]
    guides.insert(0, ("interactive-canada", {"title": "Interactive Canada", "intro": "Turn the night sky, catch a planet, scan groceries or try a Canadian internet exchange panel."}))
    guides.insert(0, ("how-canada-works", {"title": "How Canada Works", "intro": "Follow a pulse through fibre, measure river flow or change a price. Try illustrated experiments with the maths and sources alongside."}))
    if (stage / "topics/holiday-workshop/index.html").is_file():
        guides.insert(0, ("holiday-workshop", {"title": "Holiday Workshop",
            "intro": "See what’s coming up in Canada, make a Christmas card or try a different activity for each occasion."}))
    guides.extend(sorted(topics.items(), key=lambda pair: pair[1]["title"].casefold()))
    entries = []
    for slug, topic in guides:
        terms = []
        for task in topic.get("tasks", []):
            tool = by_id[task["tool"]]
            terms.extend([task["tool"], tool.get("title", ""), tool.get("brand_name", ""), task["label"]])
        names = escape(" ".join(terms), quote=True)
        entries.append(f'<section data-tools="{names}"><h2><a href="/topics/{slug}/">{escape(topic["title"])}</a></h2>'
                       f'<p>{escape(topic["intro"])}</p></section>')
    search = (
        '<div class="topic-filter" hidden><label for="topic-query">Find a guide by subject or tool</label>'
        '<div><input id="topic-query" type="search" placeholder="Try Calgary or River Pulse" autocomplete="off">'
        '<button type="button" id="topic-clear">Clear</button></div>'
        '<output id="topic-total" for="topic-query" aria-live="polite"></output></div>'
        '<script type="module" src="/assets/topic-filter.js"></script>'
    )
    title = "Explore Canadian public data by topic"
    intro = "Pick a subject to start with a question, a worked example and links to the underlying public records."
    links = [(topic["title"], f"/topics/{slug}/") for slug, topic in guides]
    index = template.replace("{{TITLE}}", title).replace("{{ROUTE}}", "/topics/")
    index = index.replace("{{ACTIVITIES}}", "")
    index = index.replace("{{INTRO}}", intro).replace("{{TOPIC_SCHEMA}}", topic_schema("/topics/", title, intro, links))
    index = index.replace("{{TASKS}}", "\n".join(entries)).replace('class="wrap"', 'class="wrap topic-index"')
    index = index.replace('</p></header>', '</p>' + search + '</header>')
    index = index.replace('<a href="/topics/">All topics</a>', '<a href="/facts/">Facts</a>')
    (stage / "topics").mkdir(exist_ok=True, parents=True)
    (stage / "topics/index.html").write_text(index, encoding="utf-8")


class FieldNoteHead(HTMLParser):
    """Read the editorial modification time used by social cards and the sitemap."""

    def __init__(self):
        super().__init__()
        self.lastmod = None

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        meta = dict(attrs)
        if meta.get("property") != "article:modified_time":
            return
        try:
            modified = datetime.fromisoformat(meta.get("content") or "")
        except ValueError:
            return
        self.lastmod = modified.isoformat() if modified.tzinfo else modified.date().isoformat()


def write_search_files(stage, tools, gallery=None):
    origin = "https://coolcode.ca"
    # Project sites deploy separately and do not have directories in the hub.
    routes = {"/"} | {t["url"] for t in tools
                      if t["access"] == "browser" and t["hosting"] in {"local", "project"}}
    if (stage / "about/index.html").is_file():
        routes.add("/about/")
    if (stage / "crawl-study/index.html").is_file():
        routes.update(crawl_study.sitemap_routes())
    for section in ("explore", "feed", "places", "sources", "api", "v1", "ask", "datasets", "directory", "results", "updates"):
        if (stage / section / "index.html").is_file():
            routes.add(f"/{section}/")
    for tool in tools:
        routes.update(tool["url"] + case["path"] for case in tool.get("use_cases", []))
    modification_dates = {}
    if (stage / "news/index.html").is_file():
        routes.add("/news/")
        modified = newest_timestamp(stage / "news/feed.xml")
        if modified:
            modification_dates["/news/"] = modified
    for folder in ("field-notes", "topics", "facts", "connections", "directory", "lessons"):
        for article in (stage / folder).rglob("index.html"):
            route = "/" + quote(article.parent.relative_to(stage).as_posix()) + "/"
            routes.add(route)
            if folder in ("field-notes", "lessons"):
                head = FieldNoteHead()
                head.feed(article.read_text(encoding="utf-8").partition("</head>")[0])
                if head.lastmod:
                    modification_dates[route] = head.lastmod

    if gallery:
        modification_dates[visual_gallery.ROUTE] = gallery['modified']
        ElementTree.register_namespace('image', 'http://www.google.com/schemas/sitemap-image/1.1')
    sitemap = ElementTree.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for route in sorted(routes):
        entry = ElementTree.SubElement(sitemap, "url")
        ElementTree.SubElement(entry, "loc").text = origin + route
        if route in modification_dates:
            ElementTree.SubElement(entry, "lastmod").text = modification_dates[route]
        if gallery and route == visual_gallery.ROUTE:
            ns = '{http://www.google.com/schemas/sitemap-image/1.1}'
            for url in gallery['images']:
                image = ElementTree.SubElement(entry, ns+'image')
                ElementTree.SubElement(image, ns+'loc').text = url
    ElementTree.indent(sitemap)
    ElementTree.ElementTree(sitemap).write(stage / "sitemap-pages.xml", encoding="utf-8", xml_declaration=True)
    index = ElementTree.Element("sitemapindex", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    children = [origin + "/sitemap-pages.xml"] + sorted(
        origin + t["url"] + "sitemap.xml" for t in tools if t.get("result_directory") or t.get("project_sitemap"))
    for url in children:
        ElementTree.SubElement(ElementTree.SubElement(index, "sitemap"), "loc").text = url
    ElementTree.indent(index)
    ElementTree.ElementTree(index).write(stage / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (stage / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nDisallow: /crawl-study/excluded/\nSitemap: {origin}/sitemap.xml\n", encoding="utf-8")


def write_original_home(stage, page):
    """Keep the original design on the current catalogue, including local fragment links."""
    folder = stage / "v1"
    folder.mkdir()
    (folder / "index.html").write_text(page, encoding="utf-8")


def version_admin(folder):
    """Keep the admin shell and local imports on one cache key per edition."""
    page = folder / "index.html"
    if not page.exists():
        return
    assets = sorted([*folder.glob("*.mjs"), *folder.glob("*.css")])
    digest = sha256(page.read_bytes())
    for path in assets:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    version = digest.hexdigest()[:16]
    names = "|".join(re.escape(path.name) for path in assets)
    pattern = re.compile(r"""(['"])([.]/(?:%s))\1""" % names)
    for path in [page, *folder.glob("*.mjs")]:
        source = path.read_text(encoding="utf-8")
        source = pattern.sub(lambda m: m[1] + m[2] + "?v=" + version + m[1], source)
        if path == page:
            source = source.replace('name="admin-build" content="local"', f'name="admin-build" content="{version}"')
        path.write_text(source, encoding="utf-8")
    (folder / "version.json").write_text(json.dumps({"version": version}), encoding="utf-8")


def build(root=ROOT):
    categories, tools = load_catalogue(root)
    page = render(categories, tools, (root / "templates/index.html").read_text(encoding="utf-8"), root=root)
    public = PUBLIC_PATHS | {t["url"].strip("/") for t in tools if t["hosting"] == "local"}
    # Match the tracked site, also allowing new, non-ignored local files in previews.
    files = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root).decode().split("\0")
    output = root / "dist"
    require(not output.is_symlink(), "dist must not be a symlink")
    with tempfile.TemporaryDirectory(prefix="coolcode-site-") as temporary:
        stage = Path(temporary)
        for name in files:
            relative = Path(name)
            # Publish only the pure search helper shared with the local MCP
            # server. Keep it under the same symlink checks as public files.
            shared_search = name == "services/catalogue-mcp/search.mjs"
            if not name or (relative.parts[0] not in public and not shared_search):
                continue
            source = root / relative
            require(not source.is_symlink() and all(not p.is_symlink() for p in source.parents if p != root.parent), f"Symlink cannot be published: {name}")
            if not source.is_file():
                continue  # A tracked file may have been deleted in the worktree.
            require(name != "api/search.mjs", "api/search.mjs comes from services/catalogue-mcp/search.mjs")
            target = stage / ("api/search.mjs" if shared_search else relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        write_original_home(stage, page)
        category_titles = {category["id"]: category["title"] for category in categories}
        catalog = [{**{key: tool[key] for key in ("id", "title", "access", "source", "url")},
                    "genre": category_titles[tool["category"]]} for tool in tools]
        (stage / "assets/tool-catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
        unlisted = unlisted_tools(root, tools)
        write_catalogue_api(stage, categories, tools, unlisted)
        (stage / "admin/measurement-tools.json").write_text(json.dumps(unlisted + traffic_sections(root, tools), ensure_ascii=False), encoding="utf-8")
        activity_tools = [{
            "id": tool["id"], "title": tool["title"], "source": tool["source"],
            "unavailable": [probe["label"] for probe in tool["data_info"].get("probes", [])
                            if probe.get("unavailable")],
        } for tool in tools]
        (stage / "admin/activity-tools.json").write_text(json.dumps(activity_tools, ensure_ascii=False), encoding="utf-8")
        shutil.copyfile(root / "data/featured.json", stage / "admin/featured.json")
        audit_path = root / "docs/audits/litmus-2026-12-17.json"
        audit = json.loads(audit_path.read_text()) if audit_path.is_file() else {"tools":[]}
        reviewed = {item["id"]:item for item in audit["tools"]}
        policy_path = root / "data/operations/unscheduled-sources.json"
        policy = json.loads(policy_path.read_text()) if policy_path.exists() else {}
        guide = {}
        for tool in tools:
            slug = tool["id"]
            source = tool["data_info"]
            guide[slug] = {k:source[k] for k in ("mode", "detail", "cadence") if k in source}
            if slug in policy:
                guide[slug]["policy"] = policy[slug]["reason"]
            case = reviewed.get(slug)
            if case and case["url"] == tool["url"] and case.get("test_case"):
                guide[slug]["review"] = dict(date=audit["date"], task=case["test_case"],
                                              result=case["practical_review"], observed=case["observed"])
        (stage / "admin/verification-guide.json").write_text(json.dumps(guide, ensure_ascii=False), encoding="utf-8")
        version_admin(stage / "admin")
        if (stage / "sources/index.html").exists():
            (stage / "sources/registry.json").write_text(json.dumps(source_registry(tools), ensure_ascii=False), encoding="utf-8")
        (stage / "datasets").mkdir()
        dataset_template = (root / "templates/datasets.html").read_text(encoding="utf-8")
        (stage / "datasets/index.html").write_text(render_datasets(dataset_template, tools + section_datasets(root, unlisted)), encoding="utf-8")
        result_sections = []
        for category in categories:
            groups = []
            for tool in tools:
                if tool["category"] == category["id"] and (links := use_case_links(tool)):
                    label = escape(tool.get("task_label", tool["title"]))
                    groups.append(f'<h3><a href="{escape(tool["url"], quote=True)}">{label}</a></h3>{links}')
            if groups:
                result_sections.append(f'<section><h2>{escape(category["title"])}</h2>' + "".join(groups) + '</section>')
        result_dir = stage / "results"
        result_dir.mkdir()
        result_template = (root / "templates/results.html").read_text(encoding="utf-8")
        repositories = json.loads((root / "data/operations/repositories.json").read_text(encoding="utf-8"))
        comparison_links = ''.join(f'<li><a href="{item["href"]}">{escape(item["question"])}</a></li>'
                                   for item in connections.comparisons(root))
        result_template = result_template.replace("{{CONNECTION_LINKS}}", comparison_links)
        result_template = result_template.replace("{{RESULT_SCHEDULES}}", render_result_schedules(tools, repositories))
        (result_dir / "index.html").write_text(result_template.replace("{{RESULTS}}", "\n".join(result_sections)), encoding="utf-8")
        write_community_directory(stage, root)
        write_fact_pages(stage, root)
        lessons.build(stage, root)
        home_sections = write_home_preview(stage, root, categories, tools)
        connections.write_connections(stage, root, tools)
        write_topics(stage, tools, root)
        experiences.build(stage, root, tools)
        interactive_canada.build(stage, root, tools)
        update_display.write_updates(stage, root, tools)
        site_feed.write_feed(stage, root, tools, categories)
        write_layout(stage, root, tools)
        write_finder(stage, root, tools, home_sections)
        crawl_study.build(stage)
        write_search_files(stage, tools, visual_gallery.build(stage, root, tools))
        write_site_pages(stage, tools, {"/" + row["parent"] + "/" + row["id"] + "/"
                                        for row in unlisted if row.get("parent")})
        # Resolve historical share and connection fragments offline. Leave prototypes out.
        parents = [[row["id"], row["parent"]] for row in unlisted if row.get("parent")]
        for relative in ("assets/link-back.js", "v2/assets/link-back.js", "assets/tool-paths.js"):
            js = stage / relative
            if not js.is_file():
                continue
            source = js.read_text()
            require(source.count("/*MERGED_IDS*/[]") == 1, "Check merged destinations in " + relative)
            js.write_text(source.replace("/*MERGED_IDS*/[]", json.dumps(parents)))
        require((stage / "CNAME").read_text().strip() == "coolcode.ca", "Keep the CoolCode custom domain")
        for tool in tools:
            if tool["hosting"] == "local":
                require((stage / tool["url"].strip("/") / "index.html").is_file(), f"Local page excluded from build: {tool['url']}")
        if output.exists():
            shutil.rmtree(output)
        shutil.copytree(stage, output)
    return len(tools), len(categories)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate metadata and template without writing dist")
    args = parser.parse_args()
    try:
        if args.check:
            categories, tools = load_catalogue()
            render(categories, tools, (ROOT / "templates/index.html").read_text(encoding="utf-8"))
            print(f"Validated {len(tools)} tools in {len(categories)} categories")
        else:
            count, categories = build()
            print(f"Built dist/: {count} tools in {categories} categories")
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Build failed: {exc}\n")


if __name__ == "__main__":
    main()
