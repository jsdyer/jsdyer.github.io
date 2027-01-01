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
    # Use a new question as the static starting point. Daily rotation uses the same pool.
    pools["fact"].sort(key=lambda item: not item[0].endswith("#marine-midnight-date"))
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
    return {"SOLAR_GUESS": eclipse_teaser(root), "QUESTIONS": "".join(questions), "QUESTION_POOL": rotation,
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


def eclipse_teaser(root):
    """Homepage micro-puzzle. Draw both changes from one base hour at one scale."""
    inputs = root / "facts/inputs/eclipse-hour.json"
    if not inputs.is_file():
        return ""
    dataset = json.loads(inputs.read_text())
    day = next(item for item in dataset["mondays"] if item["day"] == 8)
    i = dataset["hoursEndingEST"].index(14)
    curves = []
    changes = []
    for key, colour in [("demand","#76ddd8"), ("solar","#ffcb61")]:
        trio = day[key][i:i+3]
        steps = [n - trio[0] for n in trio]
        changes.append(steps)
        coords = [(38 + 139 * j, 128 - step / 10) for j,step in enumerate(steps)]
        line = " ".join(f"{x},{y:.1f}" for x,y in coords)
        dots = "".join(f'<circle cx="{x}" cy="{y:.1f}" r="4"/>' for x,y in coords)
        curves.append(f'<polyline stroke="{colour}" stroke-width="3" fill="none" points="{line}"/>'
                      f'<g fill="{colour}">{dots}</g>')
    a, b = changes
    return f'''<div class="solar-guess">
      <div><small>Ontario · April 8, 2024</small>
        <h3>Which line followed the Sun?</h3>
        <p>One line tracks grid solar output during the eclipse. The other tracks Ontario electricity demand. Both show the change from the hour ending at 3 pm.</p>
        <details><summary>Show the answer</summary>
          <p><b>B is solar.</b> Output fell {abs(b[1])} MW, then regained {b[2]-b[1]} MW. Demand rose {a[1]} MW. Local solar panels are outside this generation series, so the two changes tell different parts of the story.</p></details>
        <div class="solar-links"><a href="/datadrawer/new-charts/eclipse/">Explore all 120 hours →</a>
        <a href="/facts/try/eclipse/">Try five Mondays →</a></div>
      </div>
      <figure>
        <svg viewBox="0 0 360 188" role="img" aria-label="Change in megawatts since 3 pm. Line A rose {a[1]} then fell to {a[2]} above the start. Line B fell {abs(b[1])} then recovered to {abs(b[2])} below the start.">
          <path d="M38 18V155M177 18V155M316 18V155" stroke="#42506b" stroke-dasharray="3 4"/>
          <path d="M38 128H316" stroke="#96a3b3"/>
          {''.join(curves)}
          <g font-size="15" text-anchor="middle" fill="#fff7e8">
            <text x="16" y="133">0</text>
            <text x="177" y="22" fill="#76ddd8">A · +{a[1]} MW</text>
            <text x="177" y="131" dy="-8" fill="#ffcb61">B · −{abs(b[1])} MW</text>
            <text x="38" y="178">3 pm</text><text x="177" y="178">4 pm</text><text x="316" y="178">5 pm</text>
            <text x="334" y="108">A</text><text x="334" y="135">B</text>
          </g>
        </svg>
        <figcaption>Hour ending (EDT) · <a href="/field-notes/quebec-electricity-montreal-eclipse/#ontario">How to read the IESO reports</a></figcaption>
      </figure>
    </div>'''
