"""Compare the same twenty calendar years in each NASA POWER grid area."""
import calendar
import json
from statistics import mean

from _bench_snapshot import generate

REV = "d01329ab9cb248e66c0c6b4d8c81a2b974a6e083"
SHA = "745999794b34eb01a0c3ee10729db9be29a6d0a833263df3c521f33e778c2962"
BASE = "https://coolcode.ca/sunledger/"


def mine(raw):
    data = json.loads(raw)
    cities = data["sources"]
    months = range(1, 13)
    values = {}
    assert data["unit"] == "kWh/m²/day" and len(cities) == 6
    for city, info in cities.items():
        col = data["columns"].index(info["slug"] + "_all")
        for m in months:
            dates = {f"{y}-{m:02d}" for y in range(2001, 2021)}
            sample = [r[col] for r in data["rows"] if r[0] in dates]
            assert dates <= {r[0] for r in data["rows"]}
            assert len(sample) == 20 and min(sample) > 0
            values[city, m] = mean(sample)
    rows = []
    L, H, W, C, M, T = "Langley", "Halifax", "Winnipeg", "Calgary", "Montréal", "Toronto"

    def add(key, title, fact, method, question, answer, others, pairs):
        a, m = pairs[0]
        b = next((city for city, _ in pairs if city != a), T)
        proof = [dict(label=f"{city} · {calendar.month_name[month]}",
                      value=f"{values[city, month]:.2f} kWh/m²/day",
                      url=BASE + "cities/" + cities[city]["slug"] + "/") for city, month in pairs]
        rows.append(dict(id="sunlight-" + key, topic="Solar energy", title=title,
            fact="In 2001–2020, " + fact, question="In Sun Ledger’s 2001–2020 averages, " + question,
            answer=answer, options=[answer, *others], evidence=proof,
            method=method + " Each value averages 20 monthly daily means before rounding. NASA POWER "
            "estimates sunlight energy reaching a horizontal surface under actual sky conditions "
            "in the grid area around each city. Clouds affect the estimates. Actual panel output "
            "also depends on factors such as tilt and efficiency. Each city profile links to its NASA series.",
            record=f"{BASE}?first={cities[a]['slug']}&second={cities[b]['slug']}&month={m}",
            source="https://power.larc.nasa.gov/docs/services/api/temporal/monthly/",
            publisher="NASA Langley Research Center POWER Project",
            snapshot="Sun Ledger · 2001–2020 monthly means · NASA data retrieved " + data["retrieved"]))

    ratio = values[L, 7] / values[L, 12]
    assert 9 < ratio < 9.2
    add("langley", "Nine December days in one July day",
        f"an average July day around Langley, BC, delivered {ratio:.1f} times as much solar energy per square metre as a December day.",
        "Divide July by December using the unrounded means.",
        "roughly how many average December days in Langley equal one July day in solar energy?",
        "9", ["3", "6", "15"], [(L, 7), (L, 12)])
    assert values[H, 6] > values[L, 6] and values[L, 7] > values[H, 7]
    add("coasts", "Two coasts nearly tied in June",
        "Halifax and Langley both averaged about 5.5 kWh/m² of sunlight a day in June. By July, Langley led by over 0.7 kWh/m² a day.",
        "Compare the two June means, then subtract Halifax from Langley in July.",
        "which month nearly tied Halifax and Langley at 5.5 kWh/m²/day?", "June",
        ["March", "July", "September"], [(H, 6), (L, 6), (H, 7), (L, 7)])
    assert values[L, 7] - values[H, 7] > .7
    leaders = [max(cities, key=lambda c: values[c, m]) for m in months]
    assert leaders[:5] == [W] * 5 and leaders[5:7] == [T, C]
    add("spring", "Five months out front",
        "Winnipeg led Sun Ledger’s six Canadian areas in daily solar energy every month from January through May. Toronto took the lead in June.",
        "Rank all six grid areas separately in each month. The chart lets you change month and compare the leaders.",
        "which area led all six in daily solar energy from January through May?", W, [T, C, H],
        [(W, m) for m in range(1, 6)] + [(T, 6)])
    assert max(values, key=values.get) == (C, 7)
    add("peak", "The brightest month across six cities",
        f"Calgary in July topped all 72 city and month combinations in Sun Ledger, averaging {values[C,7]:.2f} kWh/m² of solar energy a day.",
        "Find the highest of twelve monthly means in each area, then compare the six peaks.",
        "which area had the highest single calendar-month mean for daily solar energy?", C, [W, T, L],
        sorted([(c, max(months, key=lambda m: values[c,m])) for c in cities], key=values.get, reverse=True))
    assert values[M, 6] < values[M, 7] < values[M, 6] + .01
    add("montreal", "A summer plateau",
        "Montréal’s June and July daily solar energy averages differed by less than 0.01 kWh/m². July edged ahead.",
        "Subtract the unrounded June mean from July. Rounding each first makes the gap look slightly larger.",
        "which pair of months nearly tied around 5.76 kWh/m²/day in Montréal?", "June and July",
        ["April and May", "May and June", "July and August"], [(M, 7), (M, 6)])
    assert max(cities, key=lambda c: values[c,12]) == T and values[T,12] > values[W,12]
    add("december", "December’s leader",
        "Toronto led Sun Ledger’s six areas in December solar energy, averaging 1.17 kWh/m² a day, just ahead of Halifax.",
        "Sort the December means from highest to lowest.",
        "which area led the six in December solar energy?", T, [H, L, C],
        sorted([(c, 12) for c in cities], key=values.get, reverse=True))
    assert rows[-1]["evidence"][1]["label"].startswith(H)
    assert leaders[9] == H and values[H,10] > values[T,10]
    add("october", "An Atlantic autumn lead",
        "Halifax led Sun Ledger’s six areas in October sunlight energy, averaging 2.64 kWh/m² a day compared with Toronto’s 2.50.",
        "Rank the six October daily means.",
        "which area overtook Toronto to lead the six in October solar energy?", H, [M, C, W],
        sorted([(c, 10) for c in cities], key=values.get, reverse=True))
    assert leaders[8] == T
    gain = 100 * (values[W,2] / values[W,1] - 1)
    assert round(gain) == 86
    add("february", "A short month with a big jump",
        f"Winnipeg gained {gain:.0f}% in average daily solar energy from January to February, rising from 1.51 to 2.80 kWh/m² a day.",
        "Divide the increase by January’s mean and multiply by 100. Daily means keep the different month lengths comparable.",
        "about how much did Winnipeg’s daily solar energy increase from January to February?",
        "86%", ["16%", "36%", "136%"], [(W, 2), (W, 1)])
    return rows


if __name__ == "__main__":
    generate("sunlight", "sunledger", REV, "web/data/solar.json", SHA, mine)
