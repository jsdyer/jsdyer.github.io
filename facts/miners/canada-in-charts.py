"""Rebuild six Canadian questions from a small dated extract or its Git source."""

import argparse
import base64
import json
from pathlib import Path
import subprocess
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
REV = "62a02fb021abc5be07702a69368c44897dc461a0"
INPUT = ROOT / "facts/inputs/canada-in-charts-2026-12-09.json"
OUTPUT = ROOT / "facts/data/canada-in-charts.json"
RECORDS = {
    "dayclock": (
        "2026-12-09",
        "coverage",
        "canada-day",
        "Total, 15 years and over, all persons~Sleep~84",
    ),
    "solarplaces": (
        "2026-12-09",
        "coverage",
        "solar-roofs",
        "Langley · British Columbia~Halifax · Nova Scotia~1~5",
    ),
    "landmotion": ("2026-12-09", "coverage", "moving-ground", "Churchill~40"),
    "gdprevisions": ("2024-07", "first", "first-estimate", "2024-07"),
    "cropmaps": ("2025-01", "fraser", "fraser-fields", "2025-01"),
    "freezing": ("2025-01", "8202251", "halifax-freezing", "2025-01"),
}


def extract(repo):
    out = {"revision": REV}
    for key, (t, series, slug, at) in RECORDS.items():

        def read(name):
            return json.loads(
                subprocess.check_output(
                    ["git", "-C", repo, "show", f"{REV}:web/data/{key}/{name}"]
                )
            )

        meta = read("about.json")
        ref = read("index.json")["latest"][t]
        e = next(
            x
            for x in read(ref["file"])
            if x["period"] == t and x["hash"] == ref["hash"]
        )
        r = next(x for x in e["rows"] if x["id"] == series)
        p = r["profile"]
        if key == "dayclock":
            values = [day[84] for day in p[at.split("~")[0]]["Sleep"]]
        elif key == "solarplaces":
            values = {
                name: [p[name][i][1] for i in [0, 6]] for name in at.split("~")[:2]
            }
        elif key == "landmotion":
            values = p["Churchill"]
        elif key == "gdprevisions":
            values = p
        elif key == "cropmaps":
            grid = base64.b64decode(p["grid"])
            values = dict(
                label=p["classes"][str(p["code"])][0],
                points=grid.count(p["code"]),
                total=len(grid),
            )
        else:
            pairs = [(l, h) for l, h, *_ in p if l is not None and h is not None]
            values = dict(
                days=len(p),
                paired=len(pairs),
                crossings=sum(l < 0 < h for l, h in pairs),
            )
        out[key] = dict(
            **{k: meta[k] for k in ("url", "publisher", "attribution", "licence")},
            observed=e["observed"],
            period=t,
            series=series,
            hash=e["hash"],
            archive=f"https://github.com/jsdyer/datadrawer/blob/{REV}/web/data/{key}/{ref['file']}",
            source=r.get("source", e["source"]),
            values=values,
        )
    return out


def view(k, at=None):
    return "https://coolcode.ca/datadrawer/?" + urlencode(
        dict(card=RECORDS[k][2], at=at or RECORDS[k][3])
    )


def cards(data):
    result = []

    def add(k, q, options, answer, fact, method, proof):
        d = data[k]
        if answer not in options or d["observed"][:10] != "2026-12-09":
            raise ValueError("Review " + k)
        result.append(
            dict(
                id="canada-chart-" + k,
                topic="Canada in charts",
                title=q,
                browseQuestion=True,
                question=q,
                answer=answer,
                options=options,
                fact=fact,
                method=method,
                evidence=[dict(label=a, value=b, url=view(k, t)) for a, b, t in proof],
                record=view(k),
                source=d["url"],
                publisher=d["publisher"],
                snapshot="Data Drawer saved this edition on December 9, 2026. "
                + d["attribution"],
                input="/facts/inputs/" + INPUT.name,
            )
        )

    k = "dayclock"
    (a, lo, hi), (b, l, h) = data[k]["values"]
    add(
        k,
        "At 7 am on weekends, roughly what share of people aged 15 and up reported sleeping in Canada’s 2022–23 time survey?",
        ["20%", "40%", "60%", "80%"],
        f"{round(b,-1):.0f}%",
        f"At 7 am the survey estimated {b}% asleep on weekends and {a}% on weekdays, a gap of {b-a:.1f} percentage points.",
        "Read the sleep estimates for all participants at 7 am. The survey covers the ten provinces. The ranges are the published 95% confidence intervals.",
        [
            ("Weekend", f"{b}% ({l}–{h}%)", None),
            ("Weekday", f"{a}% ({lo}–{hi}%)", None),
        ],
    )
    k = "solarplaces"
    (la, lj), (ha, hj) = data[k]["values"].values()
    if not (la < ha and lj > hj):
        raise ValueError("Check solar comparison")
    add(
        k,
        "Which city leads in January and which in July for identical 5 kW panels in Canada’s municipal solar model?",
        [
            "Halifax both months",
            "Langley both months",
            "Halifax then Langley",
            "Langley then Halifax",
        ],
        "Halifax then Langley",
        f"Halifax leads Langley by {(ha-la)*5} kWh in January. Langley leads by {(lj-hj)*5} kWh in July.",
        "Multiply the two published monthly estimates per installed kilowatt by five. Both systems face south at a tilt equal to local latitude. Individual roofs and weather vary.",
        [
            ("January", f"Halifax {ha*5} and Langley {la*5} kWh", None),
            ("July", f"Halifax {hj*5} and Langley {lj*5} kWh", None),
        ],
    )
    k = "landmotion"
    v = data[k]["values"]["up"]
    rise = v * 40 / 10
    add(
        k,
        "At the modelled vertical rate near Churchill, Manitoba, how far would the ground rise in 40 years?",
        ["About 4 mm", "About 4 cm", "About 37 cm", "About 4 m"],
        f"About {rise:.0f} cm",
        f"The ground rises {rise:.1f} cm in this constant-rate example.",
        "Multiply the model’s vertical rate by 40 and divide millimetres by ten. The reference is the NAD83(CSRS) ellipsoid. Local sea level can move separately.",
        [
            ("Model rate", f"{v} mm up each year", "Churchill~1"),
            ("40 years", f"{rise:.1f} cm up", None),
        ],
    )
    k = "gdprevisions"
    (start, a), *_, (end, b) = data[k]["values"]
    add(
        k,
        "Canada first reported 0.3% real GDP growth for July to September 2024. What did the November 2026 release say about that quarter?",
        ["−0.3%", "0.3%", "0.6%", "0.9%"],
        f"{b}%",
        f"The estimate changed from {a}% to {b}% growth, a revision of {b-a:.1f} percentage points.",
        "Compare two releases for the same quarter. Both measure the seasonally adjusted change in real GDP from the previous quarter. Later releases may revise it again.",
        [(start, f"{a}%", None), (end, f"{b}%", None)],
    )
    k = "cropmaps"
    v = data[k]["values"]
    pct = 100 * v["points"] / v["total"]
    add(
        k,
        "About what share of the Fraser Valley sample points did the 2025 crop map classify as pasture or forage?",
        ["5%", "20%", "45%", "80%"],
        f"{round(pct)}%",
        f"The map labelled {v['points']:,} of {v['total']:,} samples as pasture or forage ({pct:.1f}%).",
        "Count one class in the displayed 96 by 96 grid. This describes a selected window of satellite classifications. It cannot establish the acreage of the whole Fraser Valley.",
        [
            ("Class", v["label"], None),
            ("Sample", f"{v['points']:,} of {v['total']:,}", None),
        ],
    )
    k = "freezing"
    v = data[k]["values"]
    n = v["crossings"]
    add(
        k,
        "On how many recorded days in 2025 did the air go both below and above freezing at Halifax Stanfield station 8202251?",
        ["30", "60", "90", "120"],
        str(n),
        f"Halifax Stanfield recorded {n} days with temperatures both above and below 0 °C in 2025.",
        "Count each day once using both air temperature readings. Touching zero alone does not count. A day can cross zero more than once.",
        [
            ("Paired readings", f"{v['paired']} of {v['days']} days", None),
            ("Both sides of zero", f"{n} days", None),
        ],
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = extract(args.checkout) if args.checkout else json.loads(INPUT.read_text())
    if data["revision"] != REV:
        raise ValueError("Wrong edition")
    for path, items in [(INPUT, data), (OUTPUT, cards(data))]:
        text = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if path.read_text() != text:
                raise SystemExit("Review " + str(path))
        else:
            path.write_text(text)
