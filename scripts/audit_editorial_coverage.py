"""List public browser tools missing a gallery preview or a curated topic task."""
import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BASELINE = Path("docs/audits/litmus-2026-12-17.json")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def baseline_ids(document):
    """Accept a dated visitor review or a previous data/tools.json."""
    rows = document["tools"] if isinstance(document, dict) else document
    if not isinstance(rows, list) or not rows:
        raise ValueError("The baseline must contain a nonempty list of tool records.")
    ids = {row["id"] for row in rows}
    if len(ids) != len(rows) or not all(isinstance(key, str) and key for key in ids):
        raise ValueError("Expected one distinct ID per baseline tool.")
    return ids


def coverage(catalogue, gallery, topics, previous=()):
    tools = {t["id"]: t for t in catalogue if t["access"] == "browser" and t["id"] not in previous}
    # The gallery can also feature a lesson or guide with the same ID as a tool.
    # Only a link to the tool or one of its registered examples earns credit.
    destinations = {}
    for key, tool in tools.items():
        destinations[tool["url"]] = key
        for case in tool.get("use_cases", []):
            destinations[tool["url"] + case["path"]] = key

    rows = {key: {"title": tools[key]["title"], "gallery": [], "topics": []}
            for key in sorted(tools)}
    for card in gallery["cards"]:
        url = urlsplit(card["href"])
        if not url.scheme and not url.netloc and url.path in destinations:
            rows[destinations[url.path]]["gallery"].append(card["href"])
    for slug, topic in sorted(topics.items()):
        for key in {task["tool"] for task in topic["tasks"]} & rows.keys():
            rows[key]["topics"].append(slug)

    return {
        "reviewed": len(rows),
        "missing_gallery": [key for key, row in rows.items() if not row["gallery"]],
        "missing_topic": [key for key, row in rows.items() if not row["topics"]],
        "neither": [key for key, row in rows.items() if not row["gallery"] and not row["topics"]],
        "tools": rows,
    }


def built_discovery(report, catalogue, root):
    """Add optional editorial paths without counting incidental text mentions."""
    site = root / 'dist'
    rows = report['tools']
    paths = {t['url']: t['id'] for t in catalogue if t['id'] in rows}
    prompts = read(root / 'facts/prompts.json')

    def owner(url):
        url = urlsplit(url)
        if (url.scheme or url.netloc) and (url.scheme, url.netloc) != ('https', 'coolcode.ca'):
            return None
        # Use the longest matching tool route so nested tools keep their own credit.
        path = url.path
        while path:
            if path in paths:
                return paths[path]
            path = path.rstrip('/').rpartition('/')[0]
            if path:
                path += '/'
        return None

    for row in rows.values():
        row.update(facts=[], questions=[], highlights=[], news=[], feed=False)
    for fact in read(site / 'facts/bank.json'):
        key = owner(fact['record'])
        if key:
            rows[key]['facts'].append(fact['id'])
            if fact['id'] in prompts:
                rows[key]['questions'].append(fact['id'])
    for pick in read(root / 'data/finder-highlights.json'):
        key = owner(pick['href'])
        if key:
            rows[key]['highlights'].append(pick['href'])
    for card in read(site / 'feed/cards.json'):
        if card['kind'] == 'tools' and card['owner'] in rows:
            rows[card['owner']]['feed'] = True
        if card['kind'] == 'news':
            key = owner(card['url'])
            if key:
                rows[key]['news'].append(card['id'])
    report['missing_feed'] = [key for key, row in rows.items() if not row['feed']]
    report['discovery'] = {field: sum(bool(row[field]) for row in rows.values())
                           for field in ('gallery', 'topics', 'feed', 'news', 'facts', 'questions', 'highlights')}
    report['review_examples'] = [key for key, row in rows.items()
                                 if not (row['facts'] or row['news'] or row['highlights'])]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true", help="Review every current browser tool")
    scope.add_argument("--baseline", type=Path, metavar="FILE",
                       help=f"Compare IDs against a visitor review or catalogue (default {BASELINE})")
    parser.add_argument("--json", action="store_true", help="Include each tool’s preview links and topic slugs")
    parser.add_argument("--built", action="store_true", help="Check feed, news, facts, questions and search highlights after building")
    args = parser.parse_args(argv)
    try:
        previous = set() if args.all else baseline_ids(read(args.baseline or ROOT / BASELINE))
        catalogue = read(ROOT / "data/tools.json")
        report = coverage(catalogue, read(ROOT / "data/visual-gallery.json"),
                          read(ROOT / "data/topics.json"), previous)
        if args.built:
            built_discovery(report, catalogue, ROOT)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Cannot read editorial coverage. {exc}\n")

    report["baseline"] = None if args.all else str(args.baseline or BASELINE)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        label = "in the current catalogue" if args.all else f"added since {report['baseline']}"
        print(f"{report['reviewed']} browser tools {label}")
        for field, heading in (("neither", "Neither placement"), ("missing_gallery", "Missing gallery preview"),
                               ("missing_topic", "Missing topic task")):
            print(f"{heading} ({len(report[field])})  {', '.join(report[field])}".rstrip())
        if args.built:
            print("Tools reached · " + " · ".join(f"{key} {n}" for key, n in report['discovery'].items()))
            print("Missing feed cards", len(report['missing_feed']), ", ".join(report['missing_feed']))
            print("Consider an example in facts, news or search", len(report['review_examples']),
                  ", ".join(report['review_examples']))
    return 0


if __name__ == "__main__":
    sys.exit(main())
