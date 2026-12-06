"""Rebuild six comparisons from the pinned Grid Dark storm windows."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from _bench_snapshot import generate
from _record_cards import collection

PING = "ping-slash24"
REVISION = "79cc8bea2c98e4826d663c26eb2e729e13bfa49b"
SHA256 = "a27ef04720a8fda3340c27e91aac928b8aaaa845aa5c23bd517889b43d687dd9"


def hours(case, signal=PING):
    data = case["signals"][signal]
    result = {}
    for stamp, percent, samples, count in data["points"]:
        # These two historical windows have complete hourly coverage. A gap
        # would invalidate the run lengths and first-crossing claim below.
        assert count is not None and samples * data["nativeMinutes"] >= 30
        assert round(count / data["baseline"] * 100, 1) == percent
        result[stamp] = percent
    assert list(result) == list(range(min(result), max(result) + 1, 3600))
    return result


def report_hour(report):
    stamp = int(datetime.fromisoformat(report["time"]).timestamp())
    return stamp - stamp % 3600


def counts(case, stamp, signal=PING):
    data = case["signals"][signal]
    count, = [p[3] for p in data["points"] if p[0] == stamp]
    return f"{count:,.8g} versus {data['baseline']:,.8g} typical"


def mine(raw):
    edition = json.loads(raw)
    ns, bc = (edition["cases"][key] for key in ("fiona", "island"))
    replies, routes, west = hours(ns), hours(ns, "bgp"), hours(bc)
    cards, add = collection(
        "storm-internet", "Internet during Canadian storms", "Georgia Tech IODA",
        ns["signals"][PING]["source"],
        f"Grid Dark · IODA data retrieved {edition['retrieved']} · Utility reports reviewed {edition['powerReviewed']} · Local times",
    )

    def card(key, case, stamp, title, fact, method, question, answer, choices, evidence, report=None, bgp=False):
        event = "fiona" if case is ns else "island"
        path = f"grid-dark/?event={event}&metric={PING}&zone=local&units=percent&hour={stamp}"
        when = datetime.fromtimestamp(stamp, ZoneInfo(case["zone"])).strftime("%b %d, %Y, %H:%M %Z")
        add(key, path, title, fact, method, question, answer, choices, [("Selected hour", when), *evidence])
        row = cards[-1]
        row["source"] = case["signals"][PING]["source"]
        if bgp:
            row["evidence"].append(dict(label="Georgia Tech IODA", value="Published route measurements",
                                        url=case["signals"]["bgp"]["source"]))
        if report:
            row["evidence"].append(dict(label=case["utility"], value="Read the dated power update", url=report["url"]))

    low = min(replies, key=replies.get)
    assert low == 1664013600 and replies[low] == 46 and routes[low] == 93.4
    card("fiona", ns, low, "Did internet routes disappear when replies fell during Fiona?",
         f"During Fiona on Sept. 24, 2022, Nova Scotia’s internet reply count fell to {replies[low]:g}% of usual. Published routes still covered {routes[low]}% of the usual address space.",
         "Find the lowest hourly reply count. Divide each signal by its own median hour in the seven days before the chart. A network can publish directions to addresses even when devices there cannot answer. Neither count measures homes offline.",
         "When Nova Scotia’s reply count fell to 46% of usual during Fiona, how much of the usual address space still had published routes?",
         f"{routes[low]}%", ["46%", "54%", "6.6%"],
         [("Groups replying, hourly median", counts(ns, low)),
          ("Address groups covered by routes", counts(ns, low, "bgp"))], bgp=True)

    half = [t for t, v in replies.items() if v < 50]
    assert half == list(range(low - 4*3600, low + 6*3600, 3600))
    card("below-half", ns, half[0], "How long did replies stay below half their usual count?",
         f"On Sept. 24, 2022, Nova Scotia’s internet tests reached fewer than half the usual number of address groups for {len(half)} straight hours during Fiona.",
         "Count consecutive hourly medians below half the previous week’s typical count. The first such hour began at 3 a.m. Atlantic time. The last began at noon. Individual addresses can differ from hour to hour.",
         "During Fiona, how many consecutive hours did Nova Scotia’s reply count stay below half of typical?",
         f"{len(half)} hours", ["2 hours", "24 hours", "53 hours"],
         [("First hour below half", f"{replies[half[0]]}% of typical"),
          ("Noon hour", f"{replies[half[-1]]}%"), ("Next hour", f"{replies[half[-1]+3600]}%")])

    bulletin = min((b for b in ns["bulletins"] if b.get("time")), key=lambda b: abs(report_hour(b)-low))
    hour = report_hour(bulletin)
    assert hour-low == 53*3600 and bulletin["qualifier"] == "More than" and bulletin["metric"] == "Customers restored"
    card("restorations", ns, hour, "How far had replies recovered when power returned to over 230,000 customers?",
         f"By noon on Sept. 26, 2022, Nova Scotia Power had restored power to over {bulletin['value']:,} customers. The province’s internet reply count was {replies[hour]}% of usual that hour.",
         "Match the noon update to the hourly count, 53 hours after the lowest reading. The utility counted customers restored since Fiona began. The internet figure compares groups answering tests with a typical hour the previous week. We cannot match individual customers.",
         "What share of the usual Nova Scotia reply count did tests record at noon on September 26, 2022?",
         f"{replies[hour]}%", ["46%", "64%", "100%"],
         [("At the low", f"{replies[low]:g}%"), ("24 hours after the low", f"{replies[low+86400]:g}%"),
          ("At the power update", f"{replies[hour]}%")], report=bulletin)

    crossing = next(t for t in replies if t > low and replies[t] >= 90)
    elapsed = (crossing-low)//3600
    dips = sum(t > crossing and v < 90 for t, v in replies.items())
    assert elapsed == 87 and dips == 20
    card("rebound", ns, crossing, "Once replies reached 90% of usual, did they stay there?",
         f"After Fiona’s low, Nova Scotia’s internet reply count took {elapsed} hours to reach 90% of usual. It fell below that mark in {dips} later hours through Oct. 2, 2022.",
         "Start at the lowest hourly reading on September 24. Find the first later hour at or above 90% of the previous week’s typical count. Count every later hour below that mark, even when several fall in a row. Crossing this threshold does not establish when service returned to any home.",
         "How long after Nova Scotia’s lowest reply count during Fiona did it first reach 90% of typical?",
         f"{elapsed} hours", ["10 hours", "24 hours", "53 hours"],
         [("Hour before crossing", f"{replies[crossing-3600]}%"), ("First crossing", f"{replies[crossing]}%"),
          ("Later hours below 90%", dips)])

    west_low = min(west, key=west.get)
    report, = [b for b in bc["bulletins"] if report_hour(b) == west_low]
    assert west_low == 1732082400 and report["metric"] == "Customers without power"
    card("island-low", bc, west_low, "How large was the provincial dip during the Vancouver Island windstorm?",
         f"BC Hydro reported {report['value']:,} customers without power at 10 p.m. on Nov. 19, 2024. Even at its low, B.C.’s internet reply count was {west[west_low]}% of usual.",
         "Find the smallest provincial hourly count in the November 19–22 chart and divide by the previous week’s median hour. The utility update covers the storm area. A provincial total can hide large local disruptions.",
         "How far below typical was B.C.’s lowest provincial reply count in the November 19–22, 2024 chart?",
         f"{100-west[west_low]:.1f}%", ["0.2%", "22%", "54%"],
         [("Groups replying at the low", counts(bc, west_low))], report=report)

    report = next(b for b in bc["bulletins"] if west[report_hour(b)] > 100)
    hour = report_hour(report)
    assert report["time"] == "2024-11-20T11:30:00-08:00" and report["qualifier"] == "About"
    card("island-power", bc, hour, "Can provincial internet replies look normal while thousands still lack power?",
         f"At 11:30 a.m. on Nov. 20, 2024, BC Hydro reported about {report['value']:,} customers without power. B.C.’s internet reply count was {west[hour]}% of usual that hour.",
         "Match the 11:30 a.m. Pacific update to the 11 a.m. hour. The internet count covers all B.C. and can exceed the previous week’s median. The utility counted affected customers in the storm area. A provincial rebound cannot establish service at any one home.",
         "Roughly how many customers still lacked power at BC Hydro’s November 20, 2024 morning update at 11:30, when provincial replies were above typical?",
         f"{report['value']:,}", ["0", "5,000", "181,000"],
         [("Groups replying at 11 a.m.", counts(bc, hour))], report=report)
    return cards


if __name__ == "__main__":
    generate("storm-internet", "grid-dark", REVISION, "web/events.json", SHA256, mine)
