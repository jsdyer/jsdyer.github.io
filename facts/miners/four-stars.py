"""Reproduce five quiz readings from the Science Arcade ChromaStar models."""
import argparse
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
EDITION = "2027-01-01"
INPUT = ROOT / "inputs" / f"four-stars-{EDITION}.json"
OUTPUT = ROOT / "data/four-stars.json"
REVISION = "25893bf44370aae91d1650d8072485fc41c71101"
FILES = {
    "data.mjs": "300b110ecc9ae8686e97b39e922e2df80cb82320fc2e5d636964813acb4671c7",
    "model.mjs": "58bb2ae9ad7595d9a11e84a1e60a0b01c96b337573823a1335a97103daba5444",
}
SOURCE = "https://openstars.smu.ca/ChromaStarSVG/ChromaStarGas.html"
CREDIT = "ChromaStar by Dr. Ian Short, Saint Mary’s University"
LAB = "https://coolcode.ca/sciencearcade/four-stars/"
# Use the slider's displayed precision in the shared links.
CURSORS = {"sodium": ["589.345"], "hydrogen": ["656.000", "656.282"], "visible": ["700.0", "400.0"]}


def nm(pair):
    return 10 ** (float(pair[0]) + 7)


def extract(checkout):
    folder = checkout.resolve() / "web/four-stars"
    for name, digest in FILES.items():
        if sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Review the new {name} before using this edition")
    # Run only the two pinned modules. The normal offline check needs no Node or checkout.
    script = """import {models, edition, source} from './data.mjs';
                import {views} from './model.mjs';
                console.log(JSON.stringify({models, edition, source, views}));"""
    lab = json.loads(subprocess.check_output(["node", "--input-type=module", "-e", script], cwd=folder))
    if lab["edition"] != EDITION or lab["source"] != SOURCE:
        raise ValueError("Check the model edition and credit")
    windows = {}
    for view in lab["views"]:
        lo, hi = view["range"]
        tracks = {}
        for star in lab["models"]:
            key = star["id"]
            if "stars" in view and key not in view["stars"]:
                continue
            samples = sorted(set(map(tuple, star["raw"])), key=nm)
            wavelengths = list(map(nm, samples))
            peak = max((pair for pair in samples if lo <= nm(pair) <= hi), key=lambda pair: float(pair[1]))
            keep = {peak}
            for target in CURSORS[view["id"]]:
                i = bisect_left(wavelengths, float(target))
                if not 0 < i < len(samples):
                    raise ValueError("Missing neighbouring samples")
                keep.update(samples[i-1:i+1])
            tracks[key] = sorted(keep, key=nm)
        windows[view["id"]] = dict(range_nm=[lo, hi], tracks=tracks)
    return dict(edition=EDITION, credit=CREDIT, source=SOURCE,
                files=f"https://github.com/jsdyer/sciencearcade/tree/{REVISION}/web/four-stars",
                sha256=FILES, composition="solar", mass_solar=1,
                models={m["id"]: dict(name=m["name"], kelvin=m["t"], log_g_cgs=m["g"]) for m in lab["models"]},
                columns=["log10 wavelength (cm)", "log10 surface flux (erg s⁻¹ cm⁻² cm⁻¹)"],
                selection="Each curve retains its highest sampled flux in the window and the samples bracketing each cursor.",
                cursors_nm=CURSORS, windows=windows)


def reading(window, key, target):
    """Interpolate in physical units, then divide by this model's own window maximum."""
    points = [(nm(pair), 10 ** (float(pair[1]) - 7)) for pair in window["tracks"][key]]
    low, high = window["range_nm"]
    peak = max(y for x, y in points if low <= x <= high)
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= target <= x1 and x1 > x0:
            flux = y0 + (target - x0) * (y1 - y0) / (x1 - x0)
            return flux, 100 * flux / peak
    raise ValueError(f"No bracket for {key} at {target} nm")


def record(view, index=0):
    return f"{LAB}#view={view}&nm={CURSORS[view][index]}"


def cards(data):
    if (data["edition"], data["credit"], data["source"], data["sha256"], data["cursors_nm"]) != (
            EDITION, CREDIT, SOURCE, FILES, CURSORS):
        raise ValueError("Check the pinned edition")
    names = {key: model["name"] for key, model in data["models"].items()}

    def values(view, i=0):
        window = data["windows"][view]
        return {key: reading(window, key, float(CURSORS[view][i])) for key in window["tracks"]}

    def card(slug, title, fact, question, answer, options, method, link, evidence):
        return dict(id="four-stars-" + slug, topic="Four model stars", title=title, fact=fact,
                    question=question, browseQuestion=True, answer=answer, options=options,
                    method=method, publisher=CREDIT, source=SOURCE, record=link,
                    input="https://coolcode.ca/facts/inputs/" + INPUT.name,
                    snapshot=f"{EDITION} · Synthetic spectra at solar composition and one solar mass",
                    evidence=[dict(label=label, value=value, url=url) for label, value, url in evidence])

    sodium, centre, wing, red = values("sodium"), values("hydrogen", 1), values("hydrogen"), values("visible")
    gap, line, edge, visible = record("sodium"), record("hydrogen", 1), record("hydrogen"), record("visible")
    violet = values("visible", 1)
    top = max(centre, key=lambda k: centre[k][1])
    brightest = max(red, key=lambda k: red[k][0])
    ratio = red["hot"][0] / red["dwarf"][0]
    if (not sodium["giant"][1] > 80 > sodium["dwarf"][1] or top != "dwarf"
            or round(centre["sun"][1], 1) != round(centre["hot"][1], 1)
            or wing["sun"][1] <= wing["hot"][1] or brightest != "hot"
            or min(red, key=lambda k: red[k][1]) != brightest
            or red["dwarf"][0] <= violet["dwarf"][0] or red["sun"][0] >= violet["sun"][0]):
        raise ValueError("Model ranking changed. Review the quiz wording.")
    return [
        card("sodium", "Two stars at 4,000 K. Which is the giant?",
             f"Between two sodium dips, the model red giant recovers to {sodium['giant'][1]:.1f}% of its local peak. "
             f"The red dwarf at the same temperature reaches just {sodium['dwarf'][1]:.1f}% of its own.",
             "Between the sodium dips at 589.345 nm, which 4,000 K model clears 80% of its own local peak?",
             "Only the giant", ["Only the dwarf", "Only the giant", "Both stars", "Neither star"],
             "Read between the two dark lines. Each curve uses its highest sample from 588 to 590.5 nm as 100%. "
             "The dwarf’s surface gravity is 1,000 times the giant’s in these models. Its broader sodium lines overlap more.",
             gap, [(names[k] + " · 589.345 nm", f"{sodium[k][1]:.1f}%", gap) for k in ("giant", "dwarf")]),
        card("hydrogen", "The two red stars trade places",
             f"The model red giant leads between the sodium lines. At the red hydrogen line centre the dwarf leads "
             f"with {centre['dwarf'][1]:.1f}% of its local peak against the giant’s {centre['giant'][1]:.1f}%.",
             "Which of the four model stars stays closest to its own local peak at the hydrogen line centre, 656.282 nm?",
             names[top], list(names.values()),
             "Compare the four percentages at 656.282 nm. Each star gets its own 100% mark from its highest "
             "sample between 654.5 and 658 nm. Switch to the sodium pair to see the two cool stars change order.",
             line, [(names[k] + " · hydrogen", f"{centre[k][1]:.1f}%", line) for k in names] +
             [("Between the sodium lines", "Compare the two cool stars", gap)]),
        card("tie", "Two stars tied to one decimal place",
             f"The Sun-like and Vega-like models both read {centre['sun'][1]:.1f}% at the hydrogen line centre. "
             f"Just 0.282 nm away, the readings split to {wing['sun'][1]:.1f}% and {wing['hot'][1]:.1f}%.",
             f"Two curves appear tied at 656.282 nm. Which model reaches {wing['sun'][1]:.1f}% of its local peak at 656.000 nm?",
             names["sun"], list(names.values()),
             "The cursor rounds to one decimal place. The figures below keep three decimals at the line centre. "
             "Move to 656.000 nm to see the gap widen. Each percentage uses that star’s peak in the hydrogen window.",
             edge, [(names[k] + " · 656.282 nm", f"{centre[k][1]:.3f}%", line) for k in ("sun", "hot")] +
             [(names[k] + " · 656.000 nm", f"{wing[k][1]:.1f}%", edge) for k in ("sun", "hot")]),
        card("colour", "What changes when you turn up the heat?",
             "For two model stars with the same surface gravity, red light at 700 nm beats violet at 400 nm "
             "in the 4,000 K star. Violet wins in the 5,800 K star.",
             "Compare red (700 nm) with violet (400 nm). Which gives the higher reading at 4,000 K and then at 5,800 K?",
             "Red then violet", ["Both red", "Both violet", "Violet then red", "Red then violet"],
             "Choose Visible light. Compare 400 nm and 700 nm within each star’s curve. The dwarf and the Sun-like model "
             "have the same surface gravity and composition. This test compares two wavelengths only.",
             record("visible", 1), [(names[k] + " · " + colour, f"{readings[k][1]:.1f}%", link)
                                    for k in ("dwarf", "sun")
                                    for colour, readings, link in (("400 nm", violet, record("visible", 1)),
                                                                 ("700 nm", red, visible))]),
        card("red", "Can the lowest curve give off the most red light?",
             f"At 700 nm the Vega-like model ranks last on the relative scale. Its surface emits about "
             f"{ratio:.0f} times as much light per cm² there as the red dwarf’s.",
             "Which of the four model stars emits the most red light per square centimetre at 700 nm?",
             names[brightest], list(names.values()),
             "Each star’s 100% mark is its own highest sample from 380 to 750 nm. Use the CSV to compare equal areas. "
             "Interpolate between the samples on either side of 700 nm in the last two numeric columns. "
             "The surface fluxes below are in millions of erg per second per square centimetre per nm.",
             visible, [(names[k] + " · chart", f"{red[k][1]:.1f}%", visible) for k in ("hot", "dwarf")] +
             [(names[k] + " · surface flux", f"{red[k][0]/1e6:.2f}", visible) for k in names]),
    ]


def save(path, data, check):
    expected = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if check:
        if path.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Unexpected change in {path.name}")
    else:
        path.write_text(expected, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, help="Check the two original files in a Science Arcade checkout")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.checkout:
        save(INPUT, extract(args.checkout), args.check)
    save(OUTPUT, cards(json.loads(INPUT.read_text(encoding="utf-8"))), args.check)
