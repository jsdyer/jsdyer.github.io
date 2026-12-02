"""Build the portable preview directory from CoolCode's existing public catalogue."""
import json
from html import escape
from urllib.parse import urljoin, urlsplit

ORIGIN = "https://coolcode.ca/"
FIRST = ["halifaxtimelens", "renewalbench", "atip", "fedifootprint"]


def absolute(path, base=ORIGIN):
    url = urljoin(base, path)
    target = urlsplit(url)
    if target.scheme != "https" or not target.hostname or target.username or target.password:
        raise ValueError(f"Invalid catalogue destination {path}")
    return url


def extract(item):
    page = absolute(item["url"])
    result = {
        "id": item["id"], "name": item["title"], "topic": item["category"], "url": page,
        "description": item["description"], "task": item.get("task_label", ""),
        "tags": " ".join(item["tags"]), "browser": item["access"] == "browser",
    }
    if item["access"] == "install" or item.get("install_url"):
        result["install"] = absolute(item.get("install_url") or item["url"])
        result["requires"] = item.get("requirements", "")
    if item.get("use_cases"):
        result["examples"] = [[case["title"], absolute(case["path"], page)] for case in item["use_cases"]]
    return result


def initial_card(item, topics):
    topic = topics[item["topic"]]
    return f'''<li class="dir-card"><span class="dir-topic">{escape(topic)}</span>
<h3><a href="{escape(item["url"],quote=True)}">{escape(item["name"])}</a></h3>
<p>{escape(item["description"])}</p></li>'''


def write_home_preview(stage, root, categories, catalogue):
    tools = [extract(item) for item in catalogue]
    topics = {item["id"]: item["title"] for item in categories}
    ordered = sorted(tools, key=lambda t: (FIRST.index(t["id"]) if t["id"] in FIRST else len(FIRST),
                                           t["name"].casefold(), t["id"]))
    data = json.dumps({"topics": topics, "tools": ordered}, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    options = "".join(f'<option value="{escape(k,quote=True)}">{escape(v)}</option>' for k,v in topics.items())
    page = (root / "templates/home-v2.html").read_text(encoding="utf-8")
    tokens = {"TOPICS": options, "DATA": data, "COUNT": str(len(ordered)),
              "INITIAL": "".join(initial_card(t, topics) for t in ordered[:4])}
    for key, value in tokens.items():
        page = page.replace("{{" + key + "}}", value)
    (stage / "v2/index.html").write_text(page, encoding="utf-8")
