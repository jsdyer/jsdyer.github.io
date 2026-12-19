"""A single cacheable search index shared by every V2 exhibit."""
import json

from community_directory import entry_anchor
from fact_pages import read_collections
from news_preview import entries, ORIGIN


def build(root, exhibits=()):
    directory = json.loads((root / "data/community-directory.json").read_text(encoding="utf-8"))
    categories = {category["id"]: category["name"] for category in directory["categories"]}
    tools = json.loads((root / "data/tools.json").read_text(encoding="utf-8"))
    owners = {t["id"]: t.get("brand_name") or t["title"] for t in tools if t["access"] == "browser"}
    highlights = json.loads((root / "data/finder-highlights.json").read_text(encoding="utf-8"))
    groups = {
        "visuals": [
            [title, "/" + slug + "/", lead + " " + accent, "CoolCode Explorer " + intro]
            for slug, title, lead, accent, intro in exhibits
        ],
        "examples": [
            [pick["title"], pick["href"], owners[pick["href"].split("/")[1]],
             " ".join(pick.get("aliases", [])) or pick["title"]]
            for pick in highlights
        ],
        "facts": [
            [row["title"], row["permalink"], row["topic"], row["fact"]]
            for collection in read_collections(root).values() for row in collection
        ],
        "notes": [
            [row["title"], row["url"].removeprefix(ORIGIN), row["date"].date().isoformat(), row["summary"]]
            for row in entries(root) if row["kind"] == "Field Note"
        ],
        "sites": [
            [row["name"], "/directory/#" + entry_anchor(row), categories[row["category"]], row["description"]]
            for row in sorted(directory["entries"], key=lambda item: item["name"].casefold())
        ],
    }
    return json.dumps(groups, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
