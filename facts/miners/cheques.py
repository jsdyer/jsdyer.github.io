"""Reproduce federal paper cheque comparisons from a fixed Paper Cheque Trail edition."""
import gzip
import json
from urllib.parse import urlencode
from _bench_snapshot import generate

REV = "1327cd45c637bc45d2a11633a54507f0ce5f9a49"
SHA = "aa69d7a202f8823808e5888870ee9658ebc390c22ee06e94daa0548cc0830ebb"
SOURCE = "https://open.canada.ca/data/en/dataset/e19d7468-6f95-475a-bcfc-4141cad76268"
BASE = "https://coolcode.ca/paperchequetrail/?"
NOW, THEN = "2026-10", "2018-10"


def mine(raw):
    data = json.loads(gzip.decompress(raw))
    series, index = data["series"], data["index"]
    rows = []
    oas, cpp, ei = "014-3020000000", "014-3030000000", "014-4910000000"
    gst, corp, pei = "122-4332300000", "122-4311000450", "122-4385000000"

    def url(key, month, measure="count", other=""):
        return BASE + urlencode(dict(first=key, second=other, period=month, measure=measure, window="all"))

    def proof(key, month, measure="count"):
        r = series[key][month]
        return dict(label=f"{index['programs'][key]} · {month} · CSV row {r[0]:,}",
                    value=f"{r[11]:,} cheques among {r[3]:,} payments. Cheques totalled ${r[12]/100:,.2f} CAD.",
                    url=url(key, month, measure))

    def add(key, title, fact, question, answer, others, method, evidence, record=None):
        rows.append(dict(id="cheques-"+key, topic="Federal paper cheques", title=title, fact=fact,
                         question=question, answer=answer, options=[answer, *others],
                         method=method+" Counts refer to domestic payments. One person can receive multiple payments.",
                         evidence=evidence, record=record or evidence[0]["url"], source=SOURCE,
                         publisher="Public Services and Procurement Canada",
                         snapshot=f"Domestic Payments · {index['start']} to {index['through']} · retrieved {index['retrieved']}. CSV row numbers refer to this edition."))

    a, b = series[oas][THEN], series[oas][NOW]
    assert b[3] > a[3] and b[11] < a[11]
    decline = a[11]-b[11]
    add("oas", "More pensions, fewer envelopes",
        f"Old Age Security issued {b[3]-a[3]:,} more payments in October 2026 than in October 2018, yet it sent {decline:,} fewer paper cheques.",
        "How many fewer Old Age Security cheques were issued in October 2026 than in October 2018?",
        f"{decline:,}", ["5,314", "23,141", "153,141"],
        "Subtract the October 2018 total from the October 2026 total. Reverse the subtraction for the drop in cheques.",
        [proof(oas, NOW), proof(oas, THEN)])

    months = series[gst]
    assert set(months) == set(index["months"])
    peak, runner = sorted(months, key=lambda m: months[m][11], reverse=True)[:2]
    assert peak == "2020-04" and months[peak][11] > months[runner][11]
    add("gst-peak", "A month of millions",
        f"Canada issued {months[peak][11]:,} GST/HST credit cheques in April 2020, the highest monthly count from April 2018 through October 2026.",
        "Which month had the most GST/HST credit cheques in Canada’s April 2018 to October 2026 records?",
        "April 2020", ["July 2019", "October 2021", "January 2024"],
        f"Rank all {len(months)} monthly cheque counts in the GST/HST Credits series. The two largest are shown below.",
        [proof(gst, peak), proof(gst, runner)])

    a, b = series[cpp][THEN], series[cpp][NOW]
    pct = lambda r: 100*r[11]/r[3]
    assert b[11] > a[11] and pct(b) < pct(a)
    add("cpp", "A smaller share of a bigger total",
        f"Canada Pension Plan cheque counts rose from October 2018 to October 2026, even as their share of payments fell from {pct(a):.2f}% to {pct(b):.2f}%.",
        "How did the number and share of Canada Pension Plan payments by cheque change from October 2018 to October 2026?",
        "Count rose, share fell", ["Count fell, share rose", "Both rose", "Both fell"],
        "Divide cheques by all CPP payments in each month. The total number of payments grew faster than the cheque count.",
        [proof(cpp, NOW, "share"), proof(cpp, THEN, "share")])

    a, b = series[pei][THEN], series[pei][NOW]
    add("pei", "An Island tax credit",
        f"PEI sales tax credit payments by cheque went from {a[11]:,} in October 2018 to {b[11]:,} in October 2026, about {b[11]/a[11]:.0f} times as many.",
        "About how many times the October 2018 cheque count did the PEI sales tax credit reach in October 2026?",
        f"{b[11]/a[11]:.0f} times", ["2 times", "5 times", "30 times"],
        "Divide the later cheque count by the earlier count. These are two October observations, so the ratio says nothing about intervening months.",
        [proof(pei, NOW), proof(pei, THEN)])

    a, b = series[corp][NOW], series[oas][NOW]
    assert a[11] < b[11] and a[12] > b[12]
    add("corporate", "Fewer cheques, more dollars",
        f"In October 2026, CRA corporate income tax cheques totalled ${a[12]/1e8:.0f} million, about {a[12]/b[12]:.1f} times the value of all Old Age Security cheques that month.",
        "In October 2026, how did CRA corporate income tax cheques compare with Old Age Security cheques?",
        "Fewer cheques, higher total value", ["More cheques, lower total value", "More cheques, higher total value", "Fewer cheques, lower total value"],
        "Compare cheque counts and divide total cheque dollars in the CRA T2 series by total cheque dollars in Old Age Security. This compares payments issued by government.",
        [proof(corp, NOW, "amount"), proof(oas, NOW, "amount")], url(corp, NOW, "amount", oas))

    a, b = series[ei][THEN], series[ei][NOW]
    drop = 100*(a[11]-b[11])/a[11]
    add("ei", "Employment Insurance on paper",
        f"Employment Insurance issued {a[11]:,} cheques in October 2018 and {b[11]:,} in October 2026. That’s a {drop:.0f}% drop in cheque count.",
        "By roughly what percentage did Employment Insurance cheque counts fall between October 2018 and October 2026?",
        f"{drop:.0f}%", ["8%", "18%", "68%"],
        "Divide the decrease in cheques by the October 2018 cheque count and round to the nearest percentage point.",
        [proof(ei, NOW), proof(ei, THEN)])

    r = series[gst][NOW]
    value_share = 100*r[12]/r[4]
    add("gst-share", "Counting cheques and counting dollars",
        f"Paper cheques made up {pct(r):.2f}% of Canadian GST/HST credit payments in October 2026 but carried {value_share:.2f}% of the dollars.",
        "What share of GST/HST credit dollars went out by cheque in October 2026?",
        f"{value_share:.2f}%", [f"{pct(r):.2f}%", "9.70%", "19.70%"],
        "Divide cheque count by payment count. Separately divide cheque value by total payment value, using unrounded cents.",
        [proof(gst, NOW, "valueShare"), dict(label="All payment methods", value=f"${r[4]/100:,.2f} CAD", url=url(gst, NOW, "share"))])
    return rows


if __name__ == "__main__":
    generate("cheques", "paperchequetrail", REV, "data/edition.json.gz", SHA, mine)
