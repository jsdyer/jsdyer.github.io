"""Reuse catalogue examples, installation links and the Field Notes feed in V2."""
from html import escape
import json
from urllib.parse import urljoin

import news_preview


def shelves(root, catalogue, tools):
    by_id = {t["id"]: t for t in catalogue}
    questions = []
    for key, path, question in json.loads((root / "data/preview-questions.json").read_text()):
        tool = by_id[key]
        paths = {example["path"] for example in tool.get("use_cases", [])}
        if tool.get("result_directory"):
            paths.add(tool["result_directory"]["path"])
        if path not in paths:
            raise ValueError(f"Missing featured example for {key}: {path}")
        href = escape(urljoin(tool["url"], path))
        hidden = " hidden" if len(questions) >= 4 else ""
        questions.append(f'<li{hidden}><a href="{href}"><small>{escape(tool["title"])}</small>'
                         f'<strong>{escape(question)}</strong></a></li>')
    notes = [r for r in news_preview.entries(root) if r["kind"] == "Field Note"]
    articles = [f'<article>{news_preview.stamp(r)}<h3>{news_preview.link(r, relative=True)}</h3>'
                f'<p>{escape(r["summary"])}</p></article>' for r in notes[:2]]
    installs = [f'<li><a href="{escape(t["install"])}">{escape(t["name"])}</a>'
                f'<small>{escape(t["requires"])}</small></li>'
                for t in sorted(tools, key=lambda t: t["name"].casefold()) if t.get("install")]
    return {"QUESTIONS": "".join(questions), "LATEST_NOTES": "".join(articles),
            "INSTALL_LIST": "".join(installs), "INSTALL_TOTAL": str(len(installs))}


def gallery_picks(root, save_versioned):
    """Use the gallery's current editorial picks, including their illustrated selections."""
    gallery = json.loads((root / "data/visual-gallery.json").read_text())
    cards = {card["id"]: card for card in gallery["cards"]}
    picks = []
    for key in gallery["featured"]:
        card = cards[key]
        name = card["image"]
        image = save_versioned(name, (root / "assets/visual-data-tools" / name).read_bytes())
        picks.append(
            f'<a href="{escape(card["href"])}">'
            f'<img loading="lazy" decoding="async" src="./assets/{image}" width="720" height="450" alt="">'
            f'<span><small>{escape(card["project"])}</small>'
            f'<strong>{escape(card["title"])}</strong></span></a>'
        )
    # Keep the first three usable offline. Fetch the other choices only when requested.
    order = gallery["featured"] + [key for key in cards if key not in gallery["featured"]]
    choices = [{field: cards[key][field] for field in ("href", "project", "title", "image")}
               for key in order]
    index = save_versioned("gallery-picks.json", json.dumps(choices, ensure_ascii=False).encode())
    controls = (f'<div class="figure-controls" hidden><button type="button" data-gallery="./assets/{index}">'
                'Three more visuals ↻</button><span role="status"></span></div>')
    return controls + "".join(picks)
