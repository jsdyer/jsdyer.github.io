"""Publish versioned JSON from the validated public catalogue at build time."""
from collections import Counter
import json
import re
from urllib.parse import urljoin
from measurement import with_sections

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


def public_record(tool):
    # Explicit allowlist. Guide notes, source probes and operational metadata
    # must never become API fields just because the catalogue grows.
    if not re.fullmatch(SLUG, tool["id"]):
        raise ValueError("Invalid catalogue API filename")
    return {
        "id": tool["id"], "title": tool["title"], "description": tool["description"],
        "category": tool["category"], "access": tool["access"],
        "url": urljoin(ORIGIN, tool["url"]), "source": tool["source"], "tags": tool["tags"],
    }


def merged_catalogue_records(tools, merged):
    """Keep previously published detail links without indexing the same feature twice."""
    public = {tool["id"]: tool for tool in with_sections(tools)}
    aliases = {}
    for entry in merged:
        if "parent" not in entry:
            continue  # Never publish an unlisted prototype.
        key = entry["id"]
        host = public.get(entry["parent"])
        if (not re.fullmatch(SLUG, key) or key in public or key in aliases or not host
                or host["access"] != "browser" or host["url"] != f'/{host["id"]}/'):
            raise ValueError("Invalid merged catalogue alias")
        destinations = list(host.get("use_cases", []))
        if "result_directory" in host:
            destinations.append(host["result_directory"])
        case = next((row for row in destinations if row["path"] == key + "/"), None)
        if case is None:
            raise ValueError("Missing public destination for merged catalogue alias " + key)
        # Only reuse a historical name that is itself published in the host's tags.
        name = entry["title"].removesuffix(" · " + host["title"])
        row = public_record(host)
        row.update(id=key, title=name if name in host["tags"] else case["title"],
                   url=row["url"] + case["path"],
                   source=row["source"].rstrip("/") + "/tree/main/merged/" + key)
        aliases[key] = row
    return aliases


def write_catalogue_api(stage, categories, tools, merged=()):
    """Keep the same IDs, order and primary destinations as the public directory."""
    records = [public_record(tool) for tool in tools]
    aliases = merged_catalogue_records(tools, merged)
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
    for tool in [*records, *aliases.values()]:
        write(folder / "tools" / (tool["id"] + ".json"), tool)
