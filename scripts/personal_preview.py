"""Personal copy belongs only to the unlisted V2 pages."""
from datetime import date
from html import escape
import json
from urllib.parse import urljoin

MAIL = "mailto:jeffrey@coolcode.ca"
PROFILE = "https://github.com/jsdyer"


def link(label, url):
    if not url.startswith(("https://", "/", "mailto:")) or url.startswith("//"):
        raise ValueError("Check personal preview link")
    return f'<a href="{escape(url)}">{escape(label)}</a>'


def note(item):
    day = date.fromisoformat(item["date"])
    links = " · ".join(link(*pair) for pair in item["links"])
    anchor = f' id="{escape(item["anchor"])}"' if item.get("anchor") else ""
    return f'''<article{anchor}><time datetime="{day}">{day.strftime("%B")} {day.day}, {day.year}</time>
      <h2>{escape(item["heading"])}</h2><p>{escape(item["body"])}</p><p>{links}</p></article>'''


def build(root, preview, catalogue, save_versioned):
    data = json.loads((root / "data/preview-personal.json").read_text())
    tools = {t["id"]: t for t in catalogue}
    picks = []
    for key, path, title, tip in data["picks"]:
        tool = tools[key]
        if path and path not in {case["path"] for case in tool.get("use_cases", [])}:
            raise ValueError(f"Check the selected example for {key}")
        url = urljoin("https://coolcode.ca/", tool["url"] + path)
        picks.append(f'<li><a href="{escape(url)}"><b>{escape(title)}</b> {escape(tip)}</a></li>')
    notes = sorted(data["notes"], key=lambda n: n["date"], reverse=True)
    # Keep the original artwork in the checkout but omit it from public builds.
    (preview / "assets/jeffrey.png").unlink(missing_ok=True)
    links = (link("Ask Jeffrey", MAIL + "?subject=CoolCode%20question") + " · " +
             link("GitHub", PROFILE) + " · " + link("About CoolCode", "/about/"))
    personal = f'''<section class="personal" id="jeffrey" aria-labelledby="meet-jeffrey" data-no-print>
      <div class="personal-about">
        <h2 id="meet-jeffrey">Hi, I’m Jeffrey Dyer.</h2>
        <p>{escape(data["bio"])}</p><p class="personal-links">{links}</p>
        <details><summary>Why I build these tools</summary>
        <p>{escape(data["why"])}</p>
        <p>{link("Compare daylight in two cities", "/facts/try/sunlight/")} · {link("Ask the Record", "/ask/")}</p></details>
      </div>
      <div id="picks"><h2>Jeffrey’s picks</h2><ul>{"".join(picks)}</ul></div>
    </section>
    <nav class="side-trips" aria-label="Explore something unexpected" data-no-print>
      <a href="/detours/">Follow a rabbit hole</a>
      <a href="/detours/#weird">The weird shelf</a>
      <a href="/detours/#surprise">Surprise me</a>
      <a href="/fact-postcards/">Make a fact postcard</a>
    </nav>'''
    latest = date.fromisoformat(notes[0]["date"])
    teaser = escape(notes[0].get("teaser", ""))
    bench = f'''<section class="bench-card" id="workbench-notes" data-no-print>
      <div><h2><a href="/workbench/">From the workbench</a></h2>
      <time datetime="{notes[0]['date']}">{latest.strftime("%B")} {latest.day}, {latest.year}</time>
      <p>{escape(notes[0]["heading"])} {teaser} {link("Read the notebook →", "/workbench/")}</p>
      <p>{link("Things we learned →", "/lessons/")} Robot visits, blocked downloads and the forecast for December 32.</p></div>
      <div><h2><a href="/thanks/">A little help along the way</a></h2>
      <p>The people, public collections and software behind CoolCode. {link("Thank you →", "/thanks/")}</p></div>
    </section>'''
    folder = preview / "workbench"
    folder.mkdir(exist_ok=True)
    html = (root / "templates/personal-workbench.html").read_text()
    html = html.replace("{{NOTES}}", "".join(map(note, notes)))
    for name in ("home.css", "personal.css"):
        html = html.replace("../assets/" + name, "../assets/" + save_versioned(name, (root / "v2/assets" / name).read_bytes()))
    (folder / "index.html").write_text(html)
    return {"PERSONAL": personal, "BENCH": bench, "TAGLINE": escape(data["tagline"])}
