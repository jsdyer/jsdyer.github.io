"""Keep a short invitation visible and the catalogue's source context one click away."""
import json
import re
from html import escape


def read_notes(root, catalogue):
    notes = json.loads((root / "data/personal-tool-notes.json").read_text(encoding="utf-8"))
    unknown = set(notes) - {item["id"] for item in catalogue}
    if unknown:
        raise ValueError(f"Check V2 tool notes for {sorted(unknown)}")
    if any(not text.strip() or len(text) > 160 for text in notes.values()):
        raise ValueError("V2 invitations should be one or two short sentences")
    return notes


def opening(text):
    # Preserve abbreviations like a.m. before a lowercase word. Strip simple
    # emphasis from README excerpts and always render the result as plain text.
    plain = " ".join(text.replace("**", "").replace("`", "").split())
    return re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', plain, maxsplit=1)[0]


def context(item, override=None):
    start = opening(item["readme"]["note"])
    if len(start) > 155 or len(start) < 36 or "](" in start:
        start = opening(item["description"])
    info = item["data_info"]
    result = {
        "intro": override or start,
        "code": item["source"],
        "feedback": "https://coolcode.ca/report/?tool=" + item["id"],
        "inputs": info["detail"],
    }
    if info.get("install_detail"):
        result["installedInputs"] = info["install_detail"]
    dates = []
    for probe in info.get("probes", []):
        value = probe.get("value")
        if value:
            suffix = " (last known, check unavailable)" if probe.get("unavailable") else ""
            dates.append(f'{probe["label"]} · {value}{suffix}')
        elif probe.get("unavailable"):
            dates.append(f'{probe["label"]} · unavailable')
        if probe.get("notice") and probe["notice"] not in dates:
            dates.append(probe["notice"])
    if dates:
        result["dates"] = dates
    return result


def static_details(item):
    # Mirror catalogue.js for the four starter cards when scripts are off.
    parts = dict.fromkeys((item["description"], item["inputs"]))
    text = "".join(f'<p>{escape(line)}</p>' for line in parts if line != item["intro"])
    dates = "".join(f'<small>{escape(line)}</small>' for line in item.get("dates", []))
    name = escape(item.get("name") or item.get("title") or item["id"], quote=True)
    return f'''<a class="dir-code" href="{escape(item['code'])}" aria-label="Source code for {name}"><span aria-hidden="true">&lt;/&gt;</span> Source code</a>
<details class="dir-notes"><summary>About this tool</summary>{text}{dates}
<div><a href="{escape(item['feedback'])}">Report a problem</a></div></details>'''
