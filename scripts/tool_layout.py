"""Bundle shared navigation for existing tool includes and UI-only pages."""
import json
import re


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
    payload = json.dumps(dict(settings=settings, tools=ids, facts=facts), ensure_ascii=False, separators=(",", ":"))
    source = (root / "templates/tool-layout.js").read_text()
    if source.count("/*LAYOUT*/null") != 1:
        raise ValueError("Missing shared layout placeholder")
    # Inline the same deck used by the facts page. Some tools permit only
    # the existing classic script and cannot fetch a separate fact bank.
    deck = (root / "assets/fact-deck.mjs").read_text()
    if not deck.startswith("export default function ") or source.count("/*FACT_DECK*/null") != 1:
        raise ValueError("Check the shared fact deck export and placeholder")
    source = source.replace("/*FACT_DECK*/null", deck.removeprefix("export default ").strip())
    layout = source.replace("/*LAYOUT*/null", payload)
    (stage / "assets/tool-layout.js").write_text(layout)
    legacy = stage / "assets/tool-metrics.js"
    legacy.write_text(layout + "\n" + legacy.read_text())

    # Editorial pages keep their own footer and load only the interface.
    include = '<script defer src="/assets/tool-layout.js" referrerpolicy="no-referrer"></script>'
    for section in ("about", "directory", "field-notes", "topics", "datasets", "results"):
        for page in (stage / section).rglob("index.html"):
            html = page.read_text()
            if '<main' in html and '/assets/tool-metrics.js' not in html:
                page.write_text(html.replace('</head>', include + '\n</head>', 1))
