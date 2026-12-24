"""Publish versioned JSON from the validated public catalogue at build time."""
from collections import Counter
import json
import re
from urllib.parse import urljoin

ORIGIN = "https://coolcode.ca/"
VERSION = "coolcode.catalogue.v1"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"


def catalogue_schema():
    def record(**properties):
        return {"type": "object", "properties": properties, "required": list(properties),
                "additionalProperties": False}

    identifier = {"type": "string", "pattern": f"^{SLUG}$"}
    text = {"type": "string", "minLength": 1}
    link = {"type": "string", "format": "uri", "pattern": "^https://"}
    count = {"type": "integer", "minimum": 1}
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": ORIGIN + "api/v1/schema.json",
        "title": "CoolCode public tool catalogue",
        "$defs": {
            "category": record(id=identifier, title=text, count=count),
            "tool": record(id=identifier, title=text, description=text, category=identifier,
                           access={"enum": ["browser", "install"]}, url=link, source=link,
                           tags={"type": "array", "items": text}),
        },
        **record(schema={"const": VERSION}, count=count,
                 categories={"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/category"}},
                 tools={"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/tool"}}),
    }


def write_catalogue_api(stage, categories, tools):
    """Keep the same IDs, order and primary destinations as the public directory."""
    # Explicit allowlist. Guide notes, source probes and operational metadata
    # must never become API fields just because the catalogue grows.
    records = []
    for tool in tools:
        if not re.fullmatch(SLUG, tool["id"]):
            raise ValueError("Invalid catalogue API filename")
        records.append({
            "id": tool["id"], "title": tool["title"], "description": tool["description"],
            "category": tool["category"], "access": tool["access"],
            "url": urljoin(ORIGIN, tool["url"]), "source": tool["source"], "tags": tool["tags"],
        })
    counts = Counter(t["category"] for t in records)
    groups = [{"id": c["id"], "title": c["title"], "count": counts[c["id"]]} for c in categories]
    catalogue = {"schema": VERSION, "count": len(records), "categories": groups, "tools": records}

    # Reserve the generated namespace so a hand-written file cannot shadow a
    # record or remain online after its public catalogue entry is removed.
    folder = stage / "api/v1"
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "tools").mkdir()
    (folder / "schema.json").write_text(
        json.dumps(catalogue_schema(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def write(path, data):
        with path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")

    write(folder / "tools.json", catalogue)
    for tool in records:
        write(folder / "tools" / (tool["id"] + ".json"), tool)
