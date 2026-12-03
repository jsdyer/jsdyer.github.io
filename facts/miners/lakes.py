"""Reproduce Halifax LakeWatchers comparisons from the Lake Profiles edition."""
import json
from decimal import Decimal
from urllib.parse import urlencode

from _bench_snapshot import generate

REV = "db09348c023305049cb7d11936c7104eae4a984e"
SHA = "71a748814ea58a7df0001de2a7088467ea4b1d32f3a62b01da45a41273c314f9"
BASE = "https://coolcode.ca/lakeprofiles/"
SOURCE = ("https://services2.arcgis.com/11XBiaBYA9Ep0yNJ/arcgis/rest/services/"
          "LakeWatchers_OD_View/FeatureServer/43")


def mine(raw):
    data = json.loads(raw, parse_float=Decimal)
    stations = {s["code"]: s for s in data["stations"]}
    rows = []

    def profile(code, metric, *points):
        station = stations[code]
        dates = sorted({date for date, depth in points})
        if len(dates) > 2:
            raise ValueError("Lake Profiles compares at most two visits")
        proof, values = [], []
        for date, depth in points:
            matches = [r for r in station["values"] if r[:2] == [date, depth]]
            if len(matches) != 1 or None in matches[0][2:4]:
                raise ValueError(f"Expected one complete reading at {code} {date} {depth}")
            oxygen, temp = matches[0][2:4]
            values.append((oxygen, temp))
            url = BASE + "?" + urlencode(dict(station=code, first=dates[0], second=dates[-1],
                                              metric=metric, depth=depth))
            proof.append(dict(label=f"{station['name']} · {date} · {depth} m",
                              value=f"{temp} °C · dissolved oxygen {oxygen} mg/L", url=url))
        return proof, values

    def add(key, title, proof, fact, method, question, answer, *others):
        rows.append(dict(
            id="lakes-" + key, topic="Halifax lakes", title=title, fact=fact,
            method=method + " Depth is measured below the surface. Each reading describes the "
            "station at the time of sampling.",
            question=question, answer=answer, options=[answer, *others], evidence=proof,
            record=proof[0]["url"], source=SOURCE, publisher="Halifax Regional Municipality",
            snapshot=f"LakeWatchers · {data['start']} to {data['end']} · retrieved {data['retrieved']}"))

    p, ((_, cold), (_, warm)) = profile("WILL-SF_SD", "temperature",
                                       ("2022-08-19", 5.5), ("2022-08-19", 5))
    gap = warm - cold
    add("williams-step", "Half a metre into colder water", p,
        f"At Williams Lake in Spryfield on August 19, 2022, the temperature dropped {gap} °C in just half a metre, from {warm} °C at 5 m to {cold} °C at 5.5 m.",
        "Subtract the reading at 5.5 m from the one at 5 m on the same visit.",
        "How much colder was the water at 5.5 m than at 5 m in Spryfield’s Williams Lake on August 19, 2022?",
        f"{gap} °C", "0.1 °C", "1.1 °C", "9.8 °C")

    p, ((low, deep), (high, top)) = profile("BAY_SD", "oxygen", ("2024-08-13", 2), ("2024-08-13", 0))
    add("bayers-oxygen", "Two metres down at Bayers Lake", p,
        f"At Halifax’s Bayers Lake on August 13, 2024, temperatures at 0 and 2 m differed by {top-deep} °C, yet dissolved oxygen at 0 m was about {high/low:.0f} times as high.",
        f"Divide surface oxygen by oxygen at 2 m and round to the nearest whole multiple. The temperatures were {top} and {deep} °C.",
        "At Bayers Lake on August 13, 2024, roughly how many times as high was dissolved oxygen at the surface as at 2 m?",
        f"{high/low:.0f} times", "2 times", "10 times", "20 times")

    p, ((low, deep), (high, top)) = profile("KEA_SD", "oxygen", ("2023-08-29", 26), ("2023-08-29", 0))
    add("kearney-match", "Different temperatures, nearly equal oxygen", p,
        f"At Halifax’s Kearney Lake on August 29, 2023, the surface was {top-deep} °C warmer than the water 26 m down, yet dissolved oxygen differed by only {high-low} mg/L.",
        "Subtract the 26 m reading from the surface reading for each measure.",
        "How far apart were the dissolved oxygen readings at the surface and at 26 m in Kearney Lake on August 29, 2023?",
        f"{high-low} mg/L", "0.8 mg/L", "3.3 mg/L", "6.7 mg/L")

    p, ((spring, _), (summer, _)) = profile("BAN_SD", "oxygen", ("2023-04-18", 10), ("2023-08-14", 10))
    add("banook-visits", "Two visits to the same depth", p,
        f"Ten metres down in Dartmouth’s Lake Banook, dissolved oxygen measured {spring} mg/L on April 18, 2023, and just {summer} mg/L on August 14.",
        "Compare the same depth on two visits. The readings do not show when the change occurred.",
        "At 10 m in Lake Banook, dissolved oxygen measured 12.37 mg/L on April 18, 2023. What did the August 14 visit record?",
        f"{summer} mg/L", "3.74 mg/L", "7.01 mg/L", "12.11 mg/L")

    depths = [(r[1], code, r[0]) for code, s in stations.items() for r in s["values"]]
    depth, code, date = max(depths)
    if (code, date) != ("CHAR_SD", "2024-08-29") or sum(d == depth for d, _, _ in depths) != 1:
        raise ValueError("Review deepest sample")
    p, ((_, temp), _) = profile(code, "temperature", (date, depth), (date, 0))
    add("charlotte-depth", "The deepest sample", p,
        f"The deepest reading in Halifax’s 2022–24 Lake Profiles collection came from Lake Charlotte. On August 29, 2024, the water measured {temp} °C at {depth} m.",
        f"Find the greatest sampling depth across {len(depths):,} readings at {len(stations)} stations. "
        "This ranks sampling depths. The lake bed may be deeper.",
        "Which lake supplied the deepest sample in the 2022–24 Halifax Lake Profiles collection?",
        stations[code]["name"], "Kearney Lake", "Tucker Lake", "Lake Banook")

    p, ((_, deep), (_, top)) = profile("OAT_SD", "temperature", ("2022-04-28", 8.5), ("2022-04-28", 0))
    add("oat-hill-warmth", "Warmer below the surface", p,
        f"At Oat Hill Lake in Dartmouth on April 28, 2022, the water was warmer 8.5 m down ({deep} °C) than at the surface ({top} °C).",
        "Subtract the surface reading from the reading at 8.5 m.",
        "Compared with the surface, how warm was the water at 8.5 m in Oat Hill Lake on April 28, 2022?",
        f"{deep-top} °C warmer", "0.6 °C colder", "3 °C warmer", "3 °C colder")

    p, ((_, a), (_, b), (_, c), (_, d)) = profile("CHO_SD", "temperature",
        ("2022-08-18", 10), ("2024-08-16", 10), ("2022-08-18", 0), ("2024-08-16", 0))
    add("chocolate-august", "Two Augusts at Chocolate Lake", p,
        f"At Halifax’s Chocolate Lake, August visits in 2022 and 2024 were just {c-d} °C apart at the surface. At 10 m, the readings differed by {a-b} °C.",
        "Compare August 18, 2022 with August 16, 2024 at each depth. Each reading represents a single visit.",
        "How far apart were Chocolate Lake’s 10 m temperatures on August 18, 2022 and August 16, 2024?",
        f"{a-b} °C", "0.2 °C", "2.4 °C", "5.8 °C")

    p, ((mid, _), (top, _), (deep, _)) = profile("SEC_SD", "oxygen",
        ("2024-08-22", 5), ("2024-08-22", 0), ("2024-08-22", 11))
    add("second-middle", "More oxygen below the surface", p,
        f"At Second Lake in the Halifax region on August 22, 2024, dissolved oxygen was higher at 5 m ({mid} mg/L) than at the surface ({top}) or at 11 m ({deep}).",
        "Compare the three specified depths from the same visit.",
        "At Second Lake on August 22, 2024, which of the readings at 0, 5 and 11 m had the most dissolved oxygen?",
        "5 m", "Surface", "11 m", "All three tied")

    p, ((_, a), (_, b), (_, c), (_, d)) = profile("TUC_SD", "temperature",
        ("2024-05-22", 20), ("2024-08-07", 20), ("2024-05-22", 0), ("2024-08-07", 0))
    add("tucker-summer", "Summer barely registered at 20 metres", p,
        f"At Tucker Lake in the Halifax region, the surface was {d-c} °C warmer on August 7 than on May 22, 2024. At 20 m, the difference was just {b-a} °C.",
        "Subtract the May reading from the August reading separately at each depth.",
        "How much warmer was Tucker Lake at 20 m on August 7 than on May 22, 2024?",
        f"{b-a} °C", "1.8 °C", "3.5 °C", "6.5 °C")
    return rows


if __name__ == "__main__":
    generate("lakes", "lakeprofiles", REV, "web/data/profiles.json", SHA, mine)
