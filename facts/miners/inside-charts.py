"""Five dated Data Drawer questions. Reproduce from the small saved input offline."""

import argparse
import calendar
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "facts/inputs/inside-charts-2026-12-09.json"
OUTPUT = ROOT / "facts/data/inside-charts.json"
REV = "d79ed2dee91192c8be189b1b4cd2276344410fe3"
DATES = {
    "ontariomonths": ["2020-01", "2023-01"],
    "usnotes": [f"{y}-01" for y in range(2005, 2018)],
    "moonlight": ["2027-01-22", "2027-07-18"],
    "fremont": ["2025-07"],
}


def extract(repo):
    out = {"revision": REV}
    for key, dates in DATES.items():

        def read(name):
            return json.loads(
                subprocess.check_output(
                    ["git", "-C", repo, "show", f"{REV}:web/data/{key}/{name}"]
                )
            )

        meta = read("about.json")
        index = read("index.json")["latest"]
        data = out[key] = {
            k: meta[k] for k in ("url", "publisher", "attribution", "licence")
        }
        for t in dates:
            ref = index[t]
            e = next(
                x
                for x in read(ref["file"])
                if x["hash"] == ref["hash"] and x["period"] == t
            )
            which = {
                "moonlight": "diameter",
                "ontariomonths": "births" if t.startswith("2023") else "marriages",
                "usnotes": "100",
                "fremont": "weekday",
            }[key]
            r = next(x for x in e["rows"] if x["id"] == which)
            data[t] = dict(
                observed=e["observed"],
                hash=e["hash"],
                source=e["source"],
                series=which,
                archive=f"https://github.com/jsdyer/datadrawer/blob/{REV}/web/data/{key}/{ref['file']}",
            )
            if key == "moonlight":
                km, lit, size, _ = r["profile"]
                data["url"] = r["second"]
                data[t].update(km=km, lit=lit, arcseconds=size)
            elif key == "usnotes":
                counts = r["profile"][0]
                data[t].update(ones_billions=counts[0], hundreds_billions=counts[6])
            elif key == "fremont":
                days, totals = r["profile"]
                data[t].update(
                    days_mon_fri_sat_sun=days, hourly_totals_mon_fri_sat_sun=totals
                )
            else:
                data[t]["jan_to_dec"] = r["profile"]
    return out


def chart(slug, t):
    return f"https://coolcode.ca/datadrawer/?card={slug}&at={t}"


def hour(h):
    return f"{h%12 or 12} {'am' if h<12 else 'pm'}"


def cards(data):
    out = []

    def add(key, slug, t, q, fact, method, answer, options, proof):
        d = data[key]
        if answer not in options or d[t]["observed"][:10] != "2026-12-09":
            raise ValueError("Review quiz against its dated source")
        out.append(
            dict(
                id="inside-" + slug,
                topic="Inside the charts",
                title=q,
                browseQuestion=True,
                fact=fact,
                method=method,
                question=q,
                answer=answer,
                options=options,
                evidence=[
                    dict(label=l, value=v, url=chart(slug, date))
                    for l, v, date in proof
                ],
                record=chart(slug, t),
                source=d["url"],
                publisher=d["publisher"],
                snapshot="Data Drawer collected this edition on December 9, 2026. "
                + d["attribution"],
                input="/facts/inputs/" + INPUT.name,
            )
        )

    counts = data["ontariomonths"]["2023-01"]["jan_to_dec"]
    per_day = [n / calendar.monthrange(2023, m)[1] for m, n in enumerate(counts, 1)]
    top = counts.index(max(counts))
    daily = per_day.index(max(per_day))
    if (top, daily) != (9, 8):
        raise ValueError("Review birth months")
    add(
        "ontariomonths",
        "ontario-births",
        "2023-01",
        "Which month averaged the most live births per day in Ontario in 2023?",
        f"Ontario recorded the most births in October 2023. September led per day, averaging {per_day[daily]:.1f} births against October’s {per_day[top]:.1f}.",
        "Divide each of the twelve registration totals by that month’s calendar days. Compare before rounding. The monthly totals cannot identify a particular birthday.",
        calendar.month_name[daily + 1],
        ["June", "August", "September", "October"],
        [
            (
                calendar.month_name[i + 1],
                f"{counts[i]:,} births over {calendar.monthrange(2023,i+1)[1]} days",
                "2023-01",
            )
            for i in (daily, top)
        ],
    )
    moon = data["moonlight"]
    a, b = DATES["moonlight"]
    pct = 100 * (moon[a]["arcseconds"] / moon[b]["arcseconds"] - 1)
    add(
        "moonlight",
        "moon-size",
        a,
        "On January 22 and July 18, 2027 the Moon will look nearly full. How much wider does NASA predict it will look in January at noon UTC?",
        f"NASA predicts the Moon will look {pct:.1f}% wider at noon UTC on January 22 than on July 18, 2027. Both disks are over 99.9% lit.",
        "Divide the January width by the July width, subtract one and multiply by 100. An arcsecond is 1/3,600 of a degree. These calculations use Earth’s centre and describe apparent diameter.",
        f"About {pct:.1f}%",
        ["About 1%", "About 5%", "About 13.5%", "About 30%"],
        [
            (
                t,
                f"{moon[t]['arcseconds']:,} arcseconds at {moon[t]['km']:,} km, {moon[t]['lit']}% lit",
                t,
            )
            for t in (a, b)
        ],
    )
    bills = data["usnotes"]
    cross = next(
        t
        for t in DATES["usnotes"]
        if bills[t]["hundreds_billions"] > bills[t]["ones_billions"]
    )
    before = str(int(cross[:4]) - 1) + "-01"
    add(
        "usnotes",
        "dollar-bills",
        cross,
        "Starting in 2005, which year first ended with more US $100 bills than $1 bills in circulation?",
        f"At the end of {cross[:4]} there were about {bills[cross]['hundreds_billions']} billion US $100 bills in circulation and {bills[cross]['ones_billions']} billion $1 bills.",
        "Compare the Federal Reserve’s rounded December 31 counts each year starting in 2005. Notes can be stored or held abroad. These counts cannot tell us which bills people spend more often.",
        cross[:4],
        ["2007", "2012", "2017", "2022"],
        [
            (
                t[:4],
                f"{bills[t]['hundreds_billions']} billion hundreds and {bills[t]['ones_billions']} billion ones",
                t,
            )
            for t in (before, cross)
        ],
    )
    bridge = data["fremont"]["2025-07"]
    peaks = []
    evidence = []
    for label, n, hours in zip(
        ["Monday to Friday", "Saturday and Sunday"],
        bridge["days_mon_fri_sat_sun"],
        bridge["hourly_totals_mon_fri_sat_sun"],
    ):
        if hours.count(max(hours)) != 1:
            raise ValueError("Tied peak")
        h = hours.index(max(hours))
        peaks.append(hour(h))
        evidence.append(
            (
                label,
                f"{hour(h)} to {hour(h+1)} averaged {hours[h]/n:.1f} crossings over {n} days",
                "2025-07",
            )
        )
    add(
        "fremont",
        "fremont-hours",
        "2025-07",
        "When did bike and scooter crossings peak on Seattle’s Fremont Bridge in July 2025, first on weekdays and then on weekends?",
        f"In July 2025 the busiest hour on Seattle’s Fremont Bridge bike and scooter counters began at {peaks[0]} on weekdays and {peaks[1]} on weekends.",
        "Combine both sidewalk counters. Average each local hour across complete days within its group. A round trip can count twice. Holidays stay in their usual day of the week.",
        " and ".join(peaks),
        ["7 am and noon", "8 am and 3 pm", "5 pm and 10 am", "6 pm and 6 pm"],
        evidence,
    )
    counts = data["ontariomonths"]["2020-01"]["jan_to_dec"]
    low = counts.index(min(counts))
    high = counts.index(max(counts))
    add(
        "ontariomonths",
        "wedding-season",
        "2020-01",
        "Which month had the fewest recorded marriages in Ontario in 2020?",
        f"Ontario recorded {counts[low]:,} marriages in {calendar.month_name[low+1]} 2020 and {counts[high]:,} in {calendar.month_name[high+1]}, the lowest and highest monthly totals that year.",
        "Compare all twelve monthly marriage registration counts. Switch to other years on the chart to see how the pattern changes. Counts can be revised and cannot explain the reasons for the timing.",
        calendar.month_name[low + 1],
        ["January", "April", "July", "November"],
        [
            (calendar.month_name[i + 1], f"{counts[i]:,} marriages", "2020-01")
            for i in (low, high)
        ],
    )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = extract(args.checkout) if args.checkout else json.loads(INPUT.read_text())
    if data["revision"] != REV:
        raise ValueError("Unexpected archive revision")
    for path, value in [(INPUT, data), (OUTPUT, cards(data))]:
        text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if path.read_text() != text:
                raise SystemExit("Stale " + str(path))
        else:
            path.write_text(text)


if __name__ == "__main__":
    main()
