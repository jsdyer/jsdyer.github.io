"""Reproduce hospitality findings from ISED's national 2024 financial performance data."""
import gzip
import json
from _bench_snapshot import generate

SOURCE = "https://open.canada.ca/data/en/dataset/3f9e1080-4a08-4c0f-ace7-1b94a1afd61d"
BASE = "https://coolcode.ca/businessbench/records/"


def mine(raw):
    table = {item["code"]: item for item in json.loads(gzip.decompress(raw))}
    rows = []

    def national(code):
        return table[code]["areas"]["00"]

    def proof(code, value):
        return dict(label=f"{table[code]['name']} · {national(code)['n']:,} businesses",
                    value=value, url=BASE + code + "/")

    def means(code):
        row = national(code)
        if "E" in (row["q"][0], row["q"][2]):
            raise ValueError(f"Review caution flags for {code}")
        return row["mean"][0], row["mean"][2]

    def amounts(code):
        revenue, profit = means(code)
        return proof(code, f"${revenue:,} mean revenue · ${profit:,} mean net profit")

    def add(key, title, fact, method, question, answer, others, *evidence):
        rows.append(dict(id="hospitality-2024-" + key, topic="Restaurants & lodging", title=title,
                         fact=fact, method=method + " The national sample includes incorporated and "
                         "unincorporated businesses with annual revenue from $30,000 to $5 million CAD. "
                         "Use the Canada figures in the linked profiles.",
                         question="In Canada’s 2024 $30,000–$5 million business revenue band, " + question,
                         answer=answer, options=[answer, *others], evidence=list(evidence),
                         record=evidence[0]["url"], source=SOURCE, publisher="Innovation, Science and Economic Development Canada",
                         snapshot="Statistics Canada Financial Performance Data · 2024 · Business Bench sector 72, checked 2026-11-27"))

    full, limited, mobile = "722511", "722512", "72233"
    revenue, profit = means(full)
    margin = 100 * profit / revenue
    add("restaurant-dollar", "What remains from a restaurant’s $100",
        f"Canadian full-service restaurants with $30,000–$5 million in 2024 revenue earned ${margin:.2f} in net profit per $100 of revenue overall.",
        "Divide published mean net profit by mean revenue and multiply by 100. This weights higher-revenue businesses more heavily than a simple average of individual margins.",
        "how much net profit did full-service restaurants report per $100 of revenue, using the ratio of means?",
        f"${margin:.2f}", ["$0.41", "$12.41", "$24.10"], amounts(full),
        proof(full, f"{margin:.2f}% ratio of means"))

    a, b = national(mobile)["profitable"], national(full)["profitable"]
    add("mobile-profit", "How often mobile food businesses turned a profit",
        f"In Canada’s 2024 $30,000–$5 million revenue band, {a}% of mobile food businesses were profitable, compared with {b}% of full-service restaurants.",
        "Subtract the published profitable share for full-service restaurants from the mobile food share. This measures how often businesses made a profit, independent of its size.",
        "how much higher was the profitable share in mobile food services than in full-service restaurants?",
        f"{a-b:.1f} percentage points", ["2.4 percentage points", "10.2 percentage points", "34.4 percentage points"],
        proof(mobile, f"{a}% profitable"), proof(full, f"{b}% profitable"))

    hotel, motel = "721111", "721114"
    ratios = [100 * means(code)[1] / means(code)[0] for code in (hotel, motel)]
    add("hotel-motel", "Comparing hotels and motels on the same $100",
        f"Motels earned ${ratios[1]:.2f} net per $100 of revenue and hotels earned ${ratios[0]:.2f} in Canada’s 2024 comparison of businesses with $30,000–$5 million in revenue.",
        "For each industry divide mean net profit by mean revenue, multiply by 100 and round to cents. Use the separate six-digit hotel and motel categories.",
        "how much net profit did motels report per $100 of revenue, using the ratio of means?",
        f"${ratios[1]:.2f}", [f"${ratios[0]:.2f}", "$4.09", "$24.09"], amounts(motel), amounts(hotel))

    code = "721191"
    low, _, _, high = national(code)["quartiles"]
    ratio = high / low
    add("bed-breakfast", "The revenue spread among bed and breakfasts",
        f"Among Canadian B&Bs with $30,000–$5 million in 2024 revenue, the top quarter averaged ${high:,}, about {ratio:.0f} times the bottom quarter’s average.",
        "Rank the businesses by revenue and divide the top quarter’s mean revenue by the bottom quarter’s. Both figures are group averages.",
        "how many times the bottom quarter’s mean revenue did the top quarter of bed and breakfasts average?",
        f"About {ratio:.0f} times", ["About 3 times", "About 6 times", "About 20 times"],
        proof(code, f"Top quarter · ${high:,} mean revenue"), proof(code, f"Bottom quarter · ${low:,} mean revenue"))

    other_revenue, other_profit = means(limited)
    gap = revenue - other_revenue
    difference = profit - other_profit
    add("service-gap", "A wide revenue gap and a narrow profit gap",
        f"In Canada’s 2024 $30k–$5m revenue band, full-service restaurants averaged ${gap:,} more revenue than limited-service eateries but only ${difference:,} more net profit.",
        "Subtract the limited-service mean from the full-service mean separately for revenue and net profit. Both differences use the published rounded amounts.",
        f"full-service restaurants averaged ${gap:,} more revenue than limited-service eateries. How much higher was mean net profit?",
        f"${difference:,}", ["$15,000", "$40,000", "$80,000"], amounts(full), amounts(limited))
    return rows


if __name__ == "__main__":
    generate("hospitality", "businessbench", "8c1c12e927488f2f3a797c7761bc35d7df6811d0",
             "data/2024/72.json.gz", "6727cb53c3728d374e4dc0d5ba9b976e363a2d0b667d86631c2c6a7b7c73a74c", mine)
