"""Bundle shared navigation for existing tool includes and UI-only pages."""
from collections import Counter

from measurement import unlisted_tools, traffic_sections
import update_display
import curiosity
import public_questions
import connections
import tool_paths
import json
import re
from xml.etree import ElementTree


EDITORIAL = ("places", "sources", "about", "directory", "field-notes", "topics", "datasets", "results")
COUNT_SECTIONS = (*EDITORIAL, "facts", "ask")
# Both tools promise to avoid background measurement. Keep their exceptions
# independent of navigation preferences in tool-layout.json.
NO_COUNTER = {"noticeguide", "pwncheck-kanon"}


# Short link text for the narrow discovery bar shared by every tool.
# Full questions and instructions stay on the connections pages.
BAR_LABELS = {
    "/distropilot/records/install-images/": "Linux installers and packages",
    "/federal-property-atlas/compare/": "Federal property and housing",
    "/spillledger/shared-places/": "Spills and contaminated sites",
    "/ministersays/phrases/tariffs/": "Tariffs in briefs and debates",
    "/connections/bank-complaints/": "Bank filings and complaints",
    "/connections/bill-votes/": "House votes by bill",
    "/connections/charity-funding/": "Charity grants",
    "/connections/company-costs/": "Business costs quiz",
    "/connections/government-software/": "Adobe requests and contracts",
    "/connections/halifax-streets/": "Historic Halifax shops",
    "/connections/harbour-storms/": "Halifax Harbour storms",
    "/connections/internet-providers/": "ISP bills and complaints",
    "/connections/network-replies/": "Traceroute networks",
    "/connections/ontario-ev-charging/": "Ontario EV charging costs",
    "/connections/orion/": "Orion across Canada",
    "/connections/park-wildfires/": "Jasper fires and visits",
    "/connections/parliament-lobbying/": "Debates and lobbying",
    "/connections/price-drop/": "Price adjustment or return?",
    "/connections/toronto-rental-history/": "Toronto rentals and elevators",
    "/connections/transit-weather/": "Bus delays and weather",
    "/connections/water-communities/": "Water notices and census profiles",
}


def compact_script(source):
    """Compact common JS statements before interpolating the data and user-visible text."""
    source = re.sub(r"(?m)^[ \t]*// .*$", "", source)
    if "`" in source or "\\\n" in source:
        return source
    source = re.sub(r"(?m)^[ \t]+", "", source)
    source = re.sub(r"\n{2,}", "\n", source)
    # Only rewrite statement prefixes on lines with regexes or placeholders.
    source = re.sub(r"(?m)^((?:const|let) \w+) = ", r"\1=", source)
    source = re.sub(r"(?m)^(if|for|while) \(", r"\1(", source)
    # Compact the two static templates before inserting the catalogue.
    # Leave quoted text, regular expressions and automatic semicolon
    # insertion alone. Avoid joining adjacent + or - into ++ or --.
    quoted = re.compile(r"""("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')""")
    space = re.compile(r"(?<=[=<>?:,;{}()\[\]|&*]) +| +(?=[=<>?:,;{}()\[\]|&*])")
    result = []
    for line in source.splitlines(keepends=True):
        parts = quoted.split(line)
        if not any("/" in part for part in parts[::2]):
            parts[::2] = [space.sub("", part) for part in parts[::2]]
            line = "".join(parts)
            if line.endswith((";\n", "{\n", ",\n")):
                line = line[:-1]
        result.append(line)
    return "".join(result)


def related_questions(root, tools, ids, transfers, excluded, *, feature_slots=None):
    """Pack one reviewed neighbour per tool. No visit history or live search."""
    src = root / "data/tool-questions.json"
    if not src.is_file():
        return [], []
    cfg = json.loads(src.read_text())
    public = {t["id"]: t for t in tools if t["id"] in ids and t["id"] not in NO_COUNTER}
    links = tool_paths.links(root, tools, transfers)
    highlights = root / "data/finder-highlights.json"
    deep_links = {item["href"] for item in json.loads(highlights.read_text())} if highlights.is_file() else set()
    owners = {t["id"]: t["parent"] for t in unlisted_tools(root, tools) if t.get("parent")}
    cards = {}
    for key, item in cfg["questions"].items():
        # A source can feature a specific registered activity while other
        # sources continue to point to the parent’s original question.
        if "/" in key:
            parent, _, activity = key.partition("/")
            paths = {case["path"] for case in public.get(parent, {}).get("use_cases", [])}
            if not activity or "/" in activity or activity + "/" not in paths:
                raise ValueError("Unreviewed discovery activity for " + key)
            owners[key] = parent
        owner = owners.get(key, key)
        if owner not in public:
            raise ValueError("Unknown or private question target " + key)
        tool = public[owner]
        question = item["question"]
        name = item.get("label") or tool.get("brand_name") or tool["title"]
        path = item.get("path", "")
        if not question.endswith("?") or len(question) > 90 or not name.strip():
            raise ValueError("Review discovery wording for " + key)
        if key in owners:
            path = key.split("/")[-1] + "/" + path
        # A deep link needs an existing finder highlight or a published catalogue example.
        if path and (path.startswith("/") or ".." in path or "\\" in path or
                     ("/" + owner + "/" + path not in deep_links and
                      path not in {case["path"] for case in tool.get("use_cases", [])})):
            raise ValueError("Unreviewed discovery path for " + key)
        cards[key] = [ids.index(owner), path, name, question]
    for key, target in cfg["featured"].items():
        if key not in public or target not in cards or key == owners.get(target, target):
            raise ValueError("Invalid featured tool pairing for " + key)

    # Reuse the hand-reviewed paths from the finder. Prefer a direct handoff,
    # then a shared task. In a tie keep the order chosen by the path editor.
    targets = []
    for key in ids:
        target = cfg["featured"].get(key)
        if not target or owners.get(target, target) in excluded:
            edges = links.get(key, {})
            options = (k for k in edges if k in cards and k not in excluded)
            target = max(options, key=edges.get, default=None)
        if key in public and key not in excluded and target:
            targets.append(target)
        else:
            targets.append(None)
    # Keep repeated route prefixes together in the compressed toolbar.
    # Stable ordering preserves ties without touching the chosen neighbour.
    # A section may be the only place that points to a particular question.
    # Keep its exact question key, since several targets can share a parent.
    features = cfg.get("features", {})
    for feature, target in features.items():
        if (feature not in owners or "/" in feature or target not in cards
                or owners.get(target, target) == owners[feature]):
            raise ValueError("Review the merged tool question for " + feature)
    needed = dict.fromkeys(k for k in targets if k)
    needed.update(dict.fromkeys(features.values()))
    bank = sorted(needed, key=lambda k: cards[k][1])
    slots = {key: i for i, key in enumerate(bank)}
    if feature_slots is not None:
        feature_slots.update({feature: slots[target] for feature, target in features.items()})
    return [slots.get(k) for k in targets], [cards[k] for k in bank]


def pack_prompts(ids, prompts):
    """Keep an explicit destination whenever the printed name cannot reproduce its slug."""
    packed = []
    for index, path, name, question in prompts:
        if name.isascii() and name.lower().replace(" ", "") == ids[index]:
            packed.append([name, question, path] if path else [name, question])
        else:
            packed.append([name, question, path, index])
    return packed


def prompt_columns(ids, prompts):
    """Group labels, questions, paths and optional tool indices for the toolbar."""
    columns = [[], [], [], []]
    for row in pack_prompts(ids, prompts):
        for i, column in enumerate(columns):
            value = str(row[i]) if i < len(row) else ""
            if "|" in value:
                raise ValueError("Use plain text without a pipe in toolbar prompts")
            column.append(value)
    return ["|".join(column) for column in columns]


def write_layout(stage, root, tools):
    settings = json.loads((root / "data/tool-layout.json").read_text())
    ids = sorted(t["id"] for t in tools if t["access"] == "browser")
    if not set(settings["excludeTools"]) <= set(ids) or not isinstance(settings["showFacts"], bool):
        raise ValueError("Check excludeTools and showFacts in tool-layout.json")
    links = [settings["header"], *settings["footer"]]
    if settings["announcement"] is not None:
        links.append(settings["announcement"])
    labels = [settings["shuffleLabel"], settings["evidenceLabel"]]
    if settings["notice"] is not None:
        links.append(settings["notice"])
        labels.append(settings["notice"]["text"])
    for item in links:
        if not re.fullmatch(r"/(?!/)[a-zA-Z0-9/_#.?=&%-]*", item["href"]):
            raise ValueError("Use a CoolCode path for layout links")
        labels.append(item["label"])
    if not all(isinstance(label, str) and label.strip() for label in labels):
        raise ValueError("Shared layout labels must contain text")

    facts = json.loads((stage / "facts/discovery.json").read_text())
    # Store each subject and path prefix once in the shared scripts. The
    # standalone JSON feed keeps its public format and full evidence links.
    groups = {}
    for item in facts:
        match = re.fullmatch(r"/facts/([a-z0-9-]+)/#([a-z0-9-]+)", item["href"])
        if not match:
            raise ValueError("Unexpected discovery link")
        slug, key = match.groups()
        topic, cards = groups.setdefault(slug, [item["topic"], []])
        if topic != item["topic"]:
            raise ValueError("Inconsistent discovery topic")
        # Every subject works offline. Load the remaining cards only on request.
        if len(cards) < 2:
            # Most anchors repeat the topic slug. An explicit ! marks a
            # literal ID (outside the validated alphabet of a fact anchor).
            prefix = slug + "-"
            anchor = key[len(prefix):] if key.startswith(prefix) else "!" + key
            cards.append([anchor, item["fact"]])
    # Pack related slugs together for gzip. Keep the original card order within each topic.
    groups = dict(sorted(groups.items(), reverse=True))
    # Link sources back to their own findings. Pack indices into the existing ordered lists.
    bank = stage / "facts/bank.json"
    subjects = {}
    questions = {}
    for row in public_questions.load(root, tools):
        for key in row["tools"]:
            questions.setdefault(key, []).append([row["href"], row["title"], row["answer"][0]])
    if bank.exists():
        for row in json.loads(bank.read_text()):
            tool = row["record"].removeprefix("https://coolcode.ca/").split("/")[0]
            if tool in ids and row.get("prompt"):
                questions.setdefault(tool, []).append([row["permalink"], row["prompt"], row["fact"]])
            if tool in ids and row["topicSlug"] in groups:
                subjects.setdefault(ids.index(tool), set()).add(list(groups).index(row["topicSlug"]))
    # One comma-delimited slot per browser ID, including empty ones.
    # Topic indices are integers, dates use digits and -/+, and handoffs
    # are validated slugs. Never put display text in these fields.
    settings["subjects"] = ",".join(".".join(map(str, sorted(subjects.get(i, ())))) for i in range(len(ids)))
    stories = {item.tool: dict(label=item.title, href=curiosity.href(key))
               for key, item in curiosity.EXHIBITS.items() if item.tool in ids}
    changes = update_display.load_changes(root)
    # Keep one small entry per tool in the existing sorted ID order. The
    # catalogue holds full precision, unusual measures, and retention notes.
    labels = ["Data retrieved", "Snapshot generated", "Sources checked", "Source retrieved",
              "Source checked", "Official sources checked", "Source reviewed", "Sources reviewed"]
    settings["dateLabels"] = labels

    # Most releases share a month. Store its YYYY-MM- prefix once in this
    # bundle. Leave other dates intact, even across year boundaries.
    months = Counter(changes[key]["date"][:8] for key in ids if key in changes)
    prefix = months.most_common(1)[0][0] if months else ""
    settings["datePrefix"] = prefix

    def packed_date(tool):
        code = changes.get(tool["id"], {}).get("date", "").removeprefix(prefix)
        probes = tool.get("data_info", {}).get("probes", [])
        if not any(update_display.evidence(p) for p in probes):
            return code
        first = probes[0]
        value = first.get("value") or ""
        if (first["label"] in labels and re.fullmatch(r"\d{4}-\d\d-\d\d(?: \d\d:\d\d UTC)?", value)
                and not any(p.get("unavailable") or p.get("notice") for p in probes)):
            return code + "+" + str(labels.index(first["label"])) + value[:10].removeprefix(prefix)
        return code + "+"

    by_id = {t["id"]: t for t in tools}
    settings["connections"] = [[item["href"], BAR_LABELS.get(item["href"], item["link"]),
                                [ids.index(path.split("/")[1]) for _, path in item["tools"]]]
                               for item in connections.comparisons(root)]
    # A single link per participating tool. All examples live on the connections page.
    handoffs = {}
    feature_parents = {t['id']: t['parent'] for t in unlisted_tools(root, tools) if t.get('parent')}
    settings["merged"] = feature_parents
    transfers = connections.handoffs(root, tools)
    settings["featureCards"] = {}
    settings["suggestions"], prompts = related_questions(
        root, tools, ids, transfers, settings["excludeTools"], feature_slots=settings["featureCards"])
    settings["prompts"] = prompt_columns(ids, prompts)
    for row in transfers:
        for side in ('from_id', 'to_id'):
            if row[side] not in EDITORIAL:
                handoffs.setdefault(ids.index(row[side]), row['id'])
    if any("," in value for value in handoffs.values()):
        raise ValueError("Invalid handoff slug")
    settings["handoffs"] = ",".join(handoffs.get(i, "") for i in range(len(ids)))
    settings["dates"] = ",".join(packed_date(by_id[key]) for key in ids)
    # Send only the current tool's examples. Never include visitor input in the URL.
    examples = stage / "assets/examples"
    examples.mkdir(exist_ok=True)
    examples_by_id = set()
    for key in ids:
        tool = by_id[key]
        cases = list(tool.get("use_cases", []))
        if tool.get("result_directory"):
            cases.append(tool["result_directory"])
        links = {tool["url"] + case["path"]: case["title"] for case in cases}
        entries = list(links.items()) + questions.get(key, [])
        if entries:
            examples_by_id.add(key)
            (examples / (key + ".json")).write_text(json.dumps(entries, ensure_ascii=False))
    # Optional identities for tools that still use the shared site icon.
    # The background and first foreground shape supply the navigation palette.
    marks = set()
    rules = []
    for file in sorted((root / "assets/tool-marks").glob("*.svg")):
        if file.stem in feature_parents:
            continue  # Retain the previous icon URL while the host supplies navigation.
        svg = ElementTree.parse(file).getroot()
        colours = [shape.get("fill", "") for shape in list(svg)[:2]]
        if (file.stem not in ids or svg.get("viewBox") != "0 0 64 64" or len(colours) != 2
                or not all(re.fullmatch(r"#[0-9a-fA-F]{6}", colour) for colour in colours)):
            raise ValueError(f"Check tool and palette for {file.name}")
        marks.add(file.stem)
        rules.append(f':host([data-mark="{file.stem}"]) {{ --cc-ink: {colours[0]}; --cc-accent: {colours[1]} }}')
    if rules:
        css = (root / "assets/tool-layout.css").read_text()
        (stage / "assets/tool-layout.css").write_text(css + "\n".join(rules) + "\n")
    # One digit per tool, in the same order as dates. Its three bits preserve
    # every combination of the mark, examples and questions independently.
    owners = set(questions) | {row["owner"] for row in public_questions.explorations(root, tools)}
    settings["flags"] = "".join(
        str((key in marks) + 2 * (key in examples_by_id) + 4 * (key in owners)) for key in ids)
    # Place the large facts block first so repeated tool IDs and paths in the
    # scripts remain close enough to the catalogue for gzip to reuse them.
    # Group prompts, paths and merged slugs in the same compression window
    # as the facts and tool IDs. The order of the arrays is unchanged.
    first = ("prompts", "connections", "merged", "handoffs", "featureCards")
    settings = {key: settings[key] for key in first} | settings
    payload = json.dumps(dict(groups=groups, settings=settings, tools=ids, stories=stories), ensure_ascii=False, separators=(",", ":"))
    source = (root / "templates/tool-layout.js").read_text()
    if source.count("/*LAYOUT*/null") != 1:
        raise ValueError("Missing shared layout placeholder")
    # Inline the same deck used by the facts page. Some tools permit only
    # the existing classic script and cannot fetch a separate fact bank.
    deck = (root / "assets/fact-deck.mjs").read_text()
    if not deck.startswith("export default function ") or source.count("/*FACT_DECK*/null") != 1:
        raise ValueError("Check the shared fact deck export and placeholder")
    source = source.replace("/*FACT_DECK*/null", deck.removeprefix("export default ").strip())
    source = compact_script(source)
    layout = source.replace("/*LAYOUT*/null", payload)
    (stage / "assets/tool-layout.js").write_text(layout)
    legacy = stage / "assets/tool-metrics.js"
    # Keep the feature's original ID across both paths. Match only registered pairs.
    merged = feature_parents
    extra = {}
    for row in traffic_sections(root, tools):
        extra.setdefault(row['parent'], []).append([row['path'], row['id']])
    extra_json = json.dumps(extra, separators=(",", ":"))
    routes = dict(sections=COUNT_SECTIONS, tools=sorted(set(ids) - NO_COUNTER), merged=merged, extra=extra)
    counter = compact_script(legacy.read_text())
    if counter.count("/*COUNT_ROUTES*/null") != 1:
        raise ValueError("Missing coverage placeholder in tool-metrics.js")
    standalone = counter.replace("/*COUNT_ROUTES*/null", json.dumps(routes, separators=(",", ":")))
    (stage / "assets/page-views.js").write_text(standalone)

    # The Old Web topic and both homepages load page-views.js. Only that
    # include needs their handlers. Tools still share the suggestion hook.
    start, end = "/*SITE_ONLY_START*/", "/*SITE_ONLY_END*/"
    if counter.count(start) != 1 or counter.count(end) != 1 or counter.index(start) >= counter.index(end):
        raise ValueError("Check the site-only block in tool-metrics.js")
    counter = counter.split(start)[0] + counter.split(end)[1]

    # The combined include already has the entire catalogue. Share it inside
    # a private scope, preserving the two tools that opt out of measurement.
    declaration = "const {settings, groups, tools, stories} = /*LAYOUT*/null;"
    if source.count(declaration) != 1:
        raise ValueError("Missing shared layout declaration")
    sections = json.dumps(COUNT_SECTIONS, separators=(",", ":"))
    excluded = json.dumps(sorted(NO_COUNTER), separators=(",", ":"))
    shared = f"{{sections:{sections},merged:settings.merged,extra:{extra_json},tools:tools.filter(id=>!{excluded}.includes(id))}}"
    legacy.write_text("\n".join((
        "(() => {",
        declaration.replace("/*LAYOUT*/null", payload),
        source.replace(declaration, ""),
        counter.replace("/*COUNT_ROUTES*/null", shared),
        "})();",
    )))

    # Editorial pages keep their own footer. The interface remains independent of counts.
    include = '<script defer src="/assets/tool-layout.js" referrerpolicy="no-referrer"></script>'
    for section in EDITORIAL:
        for page in (stage / section).rglob("index.html"):
            html = page.read_text()
            if '<main' in html and '/assets/tool-metrics.js' not in html:
                page.write_text(html.replace('</head>', include + '\n</head>', 1))

    # Include the collector alone where adding the full navigation would change
    # the page. Both homepages include their own scripts in their templates.
    include = '<script defer src="/assets/page-views.js?v=direct-4" referrerpolicy="no-referrer"></script>'
    local = {t["id"] for t in tools if t.get("hosting") == "local" and t["id"] in routes["tools"]}
    for section in (*COUNT_SECTIONS, *sorted(local)):
        for page in (stage / section).rglob("*.html"):
            html = page.read_text()
            if "/assets/tool-metrics.js" in html or "/assets/page-views.js" in html:
                continue
            if re.search(r'<meta\b[^>]*(?:noindex|http-equiv=["\']refresh)', html, re.I):
                continue
            page.write_text(html.replace('</head>', include + '\n</head>', 1))


def canadian_examples(path, names, rows):
    """Add a short label and a verified same-tool record URL in data/finder-canada.json.

    Choose global tools without a prominent Canadian lead. Check the record and
    homepage on mobile, then rebuild the hub. Removing an entry hides the link.
    """
    examples = json.loads(path.read_text()) if path.exists() else {}
    destinations = {row[0] for row in rows}
    for key, (label, href) in examples.items():
        if (key not in names or not label.strip() or len(label) > 80 or href not in destinations
                or not href.startswith(f"/{key}/") or not re.fullmatch(r"/[a-z0-9./-]+/", href)
                or ".." in href):
            raise ValueError(f"Check Canadian example for {key}")
    return json.dumps(examples, ensure_ascii=False, separators=(",", ":"))


def experience_navigation(rows, labels, trails):
    """Pack public paths once. Each trail reuses those indexes for all its stops."""
    positions = {row["id"]: i for i, row in enumerate(rows)}
    packed = [[row["href"], row["name"], labels.index(row["parent"]) if row["parent"] else None,
               *(positions[key] for key in row["related"])] for row in rows]
    routes = [[slug, title, [positions[key] for key in stops]]
              for slug, (title, stops) in trails.items()] if rows else []
    return json.dumps([packed, routes], ensure_ascii=False, separators=(",", ":"))


def write_finder(stage, root, tools, home_sections):
    """Attach navigation independently of page counting and fact preferences."""
    import experiences
    from tool_finder import write_index

    assets = stage / "assets"
    names, picks = write_index(stage, root, tools)
    from mark_registry import sources, stamp_pages
    marks = sources(root)
    stamp_pages(stage, marks, [t["id"] for t in tools if t.get("hosting") == "local"])
    labels = list(names)
    paths = ["" if marks.get(k) == f"/assets/browser-icons/{k}.svg" else marks.get(k) for k in labels]
    hint_file = root / "data/finder-hints.json"
    overrides = json.loads(hint_file.read_text()) if hint_file.exists() else {}
    hints = {}
    for tool in tools:
        key = tool["id"]
        if key not in names:
            continue
        hint = overrides.get(key) or tool.get("task_label")
        if not hint or hint.casefold() == names[key].casefold():
            hint = tool.get("description", "").split(". ")[0]
        hints[key] = hint.rstrip(".")
    directory = assets / "tool-index.js"
    defaults = [labels[i] for i in picks[""]]
    # write_index already checked each highlighted destination against the catalogue.
    highlight_file = root / "data/finder-highlights.json"
    highlights = json.loads(highlight_file.read_text()) if highlight_file.exists() else []
    directory.write_text(directory.read_text().replace("/*SUGGESTIONS*/[]", json.dumps(defaults))
                         .replace("/*HIGHLIGHTS*/[]", json.dumps(highlights, ensure_ascii=False, separators=(",", ":")))
                         .replace("/*HINTS*/{}", json.dumps(hints, ensure_ascii=False, separators=(",", ":"))))
    names.update({section: "Explore" for section in sorted(home_sections)})
    names.update({"feed": "The Feed", "places": "PlaceFile", "sources": "SourceWatch", "about": "About", "directory": "Community directory", "field-notes": "Field Notes",
                  "topics": "Topics", "datasets": "Datasets", "results": "Results", "facts": "Facts",
                  "ask": "Ask", "connections": "Connections", "updates": "Updates", "explore": "Explore",
                  "v1": "Classic directory", "news": "Site News", "crawl-study": "Crawl study",
                  "lessons": "Things we learned"})
    for key in json.loads((root / "data/tool-layout.json").read_text())["excludeTools"]:
        names.pop(key, None)
    # Share each browser ID across its name and recommendations. This saves
    # space for trails without adding a fetch or changing numeric offsets.
    # Keep names intact for the HTML pass, including nested local pages.
    browser_ids = set(labels)
    directory_rows = [[key, names.get(key), picks[key]] for key in labels]
    sections = {key: title for key, title in names.items() if key not in browser_ids}
    page_picks = {key: rows for key, rows in picks.items() if key not in browser_ids}
    source = (root / "templates/tool-finder.js").read_text()
    navigation = source.replace("/*NAMES*/null", json.dumps(sections, ensure_ascii=False, separators=(",", ":")))
    navigation = navigation.replace("/*TOOLS*/[]", json.dumps(directory_rows, ensure_ascii=False, separators=(",", ":")))
    # Suggestions after the reviewed prefix can be fuzzy matches. Keep those
    # in search only. Titles, hints and destinations already ship in the finder.
    reviewed = tool_paths.links(root, tools, connections.handoffs(root, tools))
    lengths = ''.join(str(min(3, len(reviewed.get(key, {}).keys() & browser_ids))) for key in labels)
    navigation = navigation.replace("/*RELATED*/null", json.dumps(lengths))
    index = (assets / "tool-finder.json").read_text()
    examples = canadian_examples(root / "data/finder-canada.json", labels, json.loads(index))
    navigation = navigation.replace("/*CANADA*/null", examples)
    activities = experience_navigation(experiences.read(root), labels, experiences.TRAILS)
    navigation = navigation.replace("/*EXPERIENCES*/[[],[]]", activities)
    navigation = navigation.replace("/*PICKS*/null", json.dumps(page_picks, separators=(",", ":")))
    navigation = navigation.replace("/*HINTS*/null", json.dumps([hints[k] for k in labels], ensure_ascii=False, separators=(",", ":")))
    navigation = navigation.replace("/*MARKS*/null", json.dumps(paths, separators=(",", ":")))
    # Standalone Pages projects already include one of these stable URLs.
    for filename in ("tool-layout.js", "tool-metrics.js"):
        path = assets / filename
        path.write_text(path.read_text() + "\n" + navigation)
    (assets / "tool-finder.js").write_text(navigation)
    # A classic script also works on tools with connect-src 'none'. Deliver the
    # index and ranker together so independently cached versions cannot disagree.
    ranker = (root / "assets/tool-finder.mjs").read_text()
    if ranker.count("export default function makeFinder") != 1:
        raise ValueError("Check the tool finder export")
    ranker = ranker.replace("export default function makeFinder", "function makeFinder")
    (assets / "tool-finder-index.js").write_text(
        "(() => {\n" + ranker + "\ndocument.currentScript.receive(makeFinder(" + index + "));\n})();\n")
    include = '<script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script>'
    for section in names:
        for page in (stage / section).rglob("*.html"):
            html = page.read_text()
            if ('</head>' not in html or re.search(r'/assets/tool-(?:layout|metrics|finder)\.js', html)
                    or re.search(r'<meta\b[^>]*http-equiv=["\']refresh', html, re.I)):
                continue
            page.write_text(html.replace('</head>', include + '\n</head>', 1))
