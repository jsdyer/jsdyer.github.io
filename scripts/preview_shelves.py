"""Reuse catalogue examples, installation links and the Field Notes feed in V2."""
from html import escape
import json
from fact_pages import read_collections, browse_prompt
import public_questions

import news_preview
from visual_gallery import FULL_NOTICES


def shelves(root, catalogue, tools):
    # A compact copy of the question links lets readers rotate without a request.
    answers = public_questions.load(root, catalogue)
    examples = public_questions.explorations(root, catalogue)
    pools = {
        "answer": [[row["href"], "Read answer · " + row["names"][0], row["title"]] for row in answers],
        "tool": [[row["href"], "Open tool · " + row["name"], row["title"]] for row in examples],
        "fact": [[row["permalink"], "Read fact · " + row.get("toolName", row["topic"]), browse_prompt(row)]
                 for rows in read_collections(root).values() for row in rows if browse_prompt(row)],
    }
    first = pools["answer"][:1] + pools["tool"][:1] + pools["fact"][:1] + pools["tool"][1:2]
    if len(first) < 4:
        first += [row for pool in pools.values() for row in pool if row not in first][:4-len(first)]
    questions = [f'<li><a href="{escape(url)}"><small>{escape(label)}</small>'
                 f'<strong>{escape(title)}</strong></a></li>' for url, label, title in first]
    rotation = json.dumps(pools, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    notes = [r for r in news_preview.entries(root) if r["kind"] == "Field Note"]
    articles = [f'<article>{news_preview.stamp(r)}<h3>{news_preview.link(r, relative=True)}</h3>'
                f'<p>{escape(r["summary"])}</p></article>' for r in notes[:2]]
    installs = [f'<li><a href="{escape(t["install"])}">{escape(t["name"])}</a>'
                f'<small>{escape(t["requires"])}</small></li>'
                for t in sorted(tools, key=lambda t: t["name"].casefold()) if t.get("install")]
    return {"QUESTIONS": "".join(questions), "QUESTION_POOL": rotation,
            "QUESTION_COUNT": str(sum(map(len, pools.values()))), "LATEST_NOTES": "".join(articles),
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
    # Keep images requiring a full source notice in the gallery, feed and guides.
    # The compact homepage rotation has room only for a title and thumbnail.
    order = gallery["featured"] + [key for key in cards if key not in gallery["featured"] and key not in FULL_NOTICES]
    choices = [{field: cards[key][field] for field in ("href", "project", "title", "image")}
               for key in order]
    index = save_versioned("gallery-picks.json", json.dumps(choices, ensure_ascii=False).encode())
    controls = (f'<div class="figure-controls" hidden><button type="button" data-gallery="./assets/{index}">'
                'Three more visuals ↻</button><span role="status"></span></div>')
    return controls + "".join(picks)
