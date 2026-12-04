"""Compare peak weeks in two archived PHAC season-ending reports."""
from datetime import date
from fractions import Fraction
import json

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    seasons = {s["label"]: s for s in data["seasons"]}
    cards, add = collection(
        "virus-peaks", "Flu and RSV test results", "Public Health Agency of Canada · FluWatch+",
        "https://health-infobase.canada.ca/respiratory-virus-surveillance/archive/",
        "Season-ending reports for 2024–25 and 2025–26 · November 30, 2026 edition",
    )

    def peak(year, area, virus):
        season = seasons[year]
        samples = season["values"][area][virus]
        assert len(samples) == len(season["weeks"]) in (52, 53)
        assert all(p is not None and n and 0 <= p <= n for p, n in samples)
        rates = [Fraction(p, n) for p, n in samples]
        index, = [i for i, rate in enumerate(rates) if rate == max(rates)]
        end = date.fromisoformat(season["weeks"][index][1])
        p, n = samples[index]
        return end, {
            "label": f"{area} · {year.replace('-', '–')} · {data['viruses'][virus]}",
            "value": f"Week ending {end} · {p:,} positive out of {n:,} tested ({p/n:.1%})",
            "url": season["report"],
        }

    def add_peaks(rows, *details):
        add(*details, [(item["label"], item["value"]) for _, item in rows])
        for point, (_, item) in zip(cards[-1]["evidence"], rows):
            point["url"] = item["url"]

    def weeks(a, b):
        days = (a - b).days
        assert days % 7 == 0
        return days // 7

    method = (
        "For each virus, place and season, find the week with the highest unrounded share of tested specimens "
        "that were positive. Testing and reporting can change. These percentages describe specimens and cannot "
        "tell us the share of residents infected."
    )
    old, new = "2024-25", "2025-26"
    bc, ns = "British Columbia", "Nova Scotia"
    earlier = [peak(old, "Canada", v) for v in ("rsv", "flu")]
    later = [peak(new, "Canada", v) for v in ("flu", "rsv")]
    assert weeks(earlier[1][0], earlier[0][0]) == 8 and weeks(later[1][0], later[0][0]) == 7
    add_peaks(
        earlier + later, "order", "respiratoryseasons/?mode=virus&season=2025-26&area=Canada&virus=flu&otherVirus=rsv",
        "Flu and RSV switched places",
        "In Canada, RSV test positivity peaked eight weeks before flu in 2024–25. The next season, flu peaked seven weeks before RSV.",
        method + " Compare the week ending dates in each pair.",
        "Which virus reached its Canadian test positivity peak first in 2025–26, and by how much?",
        "Flu by seven weeks", ["Flu by eight weeks", "RSV by seven weeks", "RSV by eight weeks"],
    )

    coast = [peak(new, area, v) for v in ("flu", "rsv") for area in (bc, ns)]
    assert [d.isoformat() for d, _ in coast] == ["2025-12-27"] * 2 + ["2026-02-14"] * 2
    add_peaks(
        coast, "coasts", "respiratoryseasons/results/peak-calendar/#s2025-26", "Two coasts shared both peak weeks",
        "BC and Nova Scotia had the same peak weeks for test positivity in 2025–26. Flu peaked the week ending December 27 and RSV the week ending February 14.",
        method,
        "BC and Nova Scotia both reached their 2025–26 flu positivity peak in late December. When did RSV positivity peak in both?",
        "Week ending February 14", ["Week ending December 27", "Week ending January 17", "Week ending March 14"],
    )

    previous = [peak(old, area, "flu") for area in (bc, ns)]
    assert previous[1][1]["value"].endswith("(35.3%)")
    assert weeks(previous[1][0], previous[0][0]) == 3 and previous[1][0] == date(2025, 3, 15)
    add_peaks(
        previous, "march", "respiratoryseasons/?mode=area&season=2024-25&area=British+Columbia&otherArea=Nova+Scotia&virus=flu",
        "Nova Scotia’s March flu peak",
        "Nova Scotia’s flu test positivity peaked at 35.3% in the week ending March 15, 2025, three weeks after BC’s peak in the same season.",
        method,
        "How far apart were the BC and Nova Scotia flu test positivity peaks in 2024–25?",
        "Three weeks", ["One week", "Five weeks", "Seven weeks"],
    )
    return cards


if __name__ == "__main__":
    generate("virus-peaks", "respiratoryseasons", "e13c9bf1024c21737c9b22fea59989fbdc689632",
             "web/data/index.json", "07da94631475f85ae7d1e485eeee18b9ec8c9ee7e465c8e2373ad05d7681dc2e", mine)
