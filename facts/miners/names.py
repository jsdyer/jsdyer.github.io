"""Reproduce Name Waves findings from a pinned edition of the published name series."""
from functools import lru_cache
from urllib.parse import parse_qs, urlencode, urlsplit

from culture_snapshot import card, evidence, run

REV = "0af339326c9afc2403f10c0c0283da7871718984"
BASE = "https://coolcode.ca/namewaves/"
NS, BC, CA = "nova-scotia", "british-columbia", "canada"


def require(condition):
    if not condition:
        raise ValueError("Review the name comparison against the selected edition")


def mine(read):
    config = {s["id"]: s for s in read("web/config.json")[0]["sources"]}
    index = read("web/data/index.json")[0]
    shards = dict(read("web/data/names.json")[0])
    load = lru_cache(None)(read)

    def series(area, sex, name):
        path = "web/data/names/" + shards[name.upper()] + ".json"
        rows = load(path)[0][name.upper()][area + "/" + sex]
        return {y: (count, rank) for y, count, rank, *_ in rows
                if type(count) is int and type(rank) is int}

    def point(area, sex, name, year):
        count, rank = series(area, sex, name)[year]
        link = BASE + "?" + urlencode(dict(name=name, area=area, sex=sex))
        group = "girls" if sex == "F" else "boys"
        return evidence(f"{name} · {group} · {year}", f"{count:,} · rank {rank:,}", link)

    def make(area, key, title, fact, method, question, answer, others, *proof):
        src = config[area]
        if area == CA:
            method += " Statistics Canada groups accented spellings with unaccented ones and estimates some small Québec counts."
        names = dict.fromkeys(parse_qs(urlsplit(item["url"]).query)["name"][0] for item in proof)
        files = ", ".join(f"{name} in names/{shards[name.upper()]}.json" for name in names)
        return dict(card("names-" + key, title, fact, method, question, answer, others, list(proof)),
                    topic="Baby names", record=proof[0]["url"], source=src["url"],
                    publisher=src["creator"], snapshot=src["source"] + " · Name Waves checked " + index["checked_at"][:10] + " · " + files,
                    input=f"https://github.com/jsdyer/namewaves/tree/{REV}/web/data")

    mary = series(NS, "F", "Mary")
    start = index["coverage"][NS + "/F"][0]
    end = next(y for y in range(start, 2026) if mary[y][1] != 1) - 1
    require((start, end, mary[end + 1][1]) == (1920, 1964, 2))
    span = end - start + 1
    yield make(NS, "mary", "Mary held first place for decades",
               f"Mary topped Nova Scotia’s list of baby girls’ names every year from {start} through {end}. That’s {span} years in a row.",
               "Follow Mary’s rank from the first year of the provincial list. Count both endpoints. Mary slipped to second in 1965.",
               "Starting in 1920, how many consecutive years did Mary rank first among Nova Scotia baby girls?",
               str(span), ["15", "25", "65"], point(NS, "F", "Mary", start),
               point(NS, "F", "Mary", end), point(NS, "F", "Mary", end + 1))

    emily, emma = (series(NS, "F", n) for n in ("Emily", "Emma"))
    ties = sorted(y for y in emily.keys() & emma.keys() if emily[y] == emma[y] and emma[y][1] == 1)
    require(ties == [1999, 2002])
    a, b = ties
    yield make(NS, "emma-emily", "The same two names tied twice",
               f"Emma and Emily tied for Nova Scotia’s top girls’ name in {a} with {emma[a][0]} babies each. They tied for first again in {b} with {emma[b][0]} each.",
               "Match the years in the two provincial top-twenty lists. Keep years when both names rank first with identical counts.",
               "Which girls’ name tied Emily for first place in Nova Scotia in both 1999 and 2002?",
               "Emma", ["Ella", "Olivia", "Ava"], *(point(NS, "F", n, y) for y in ties for n in ("Emma", "Emily")))

    robert = series(BC, "M", "Robert")
    count, rank = robert[1935]
    require((count, rank) == series(BC, "M", "John")[1935] and rank == 1)
    require(all(robert[y][1] == 1 for y in range(1937, 1959)) and robert[1936][1] > 1 and robert[1959][1] > 1)
    yield make(BC, "robert", "A tie, a pause and a 22-year run",
               f"John and Robert tied for BC’s top boys’ name in 1935 at {count} babies each. Robert then ranked first every year from 1937 through 1958.",
               "Compare the two 1935 counts. Follow Robert’s rank through 1936 and the next 22 years. The BC series publishes counts of five or more.",
               "Which boys’ name ranked first in British Columbia every year from 1937 through 1958?",
               "Robert", ["John", "William", "David"], point(BC, "M", "John", 1935),
               *(point(BC, "M", "Robert", y) for y in (1935, 1936, 1937, 1958, 1959)))

    charlotte = series(CA, "F", "Charlotte")
    earlier, later = charlotte[2019], charlotte[2025]
    require(earlier[1] == 2 and later[1] == 1 and earlier[0] > later[0])
    gap = earlier[0] - later[0]
    yield make(CA, "charlotte", "A higher rank with fewer babies",
               f"Charlotte ranked first among Canadian girls born in 2025, even though {gap} fewer babies received the name than in 2019, when it ranked second.",
               "Subtract the 2025 count from the 2019 count. The rank compares each name with others in the same year.",
               "Which name went from second among Canadian girls in 2019 to first in 2025 despite a lower count?",
               "Charlotte", ["Olivia", "Emma", "Sophia"], point(CA, "F", "Charlotte", 2019), point(CA, "F", "Charlotte", 2025))

    violet = series(CA, "F", "Violet")
    old, new = violet[1991], violet[2025]
    require(old[1] > 1000 and new[1] == 12)
    yield make(CA, "violet", "Violet climbed more than a thousand places",
               f"Violet rose from rank {old[1]:,} among Canadian girls in 1991 to rank {new[1]} in 2025. The count went from {old[0]} to {new[0]} babies.",
               f"Compare the first and last years of the national table. Subtract the later rank from the earlier one for a climb of {old[1]-new[1]:,} places.",
               "Where did Violet rank among Canadian girls born in 2025 after placing outside the top 1,000 in 1991?",
               str(new[1]), ["2", "52", "112"], point(CA, "F", "Violet", 1991), point(CA, "F", "Violet", 2025))

    def peak(sex, name):
        rows = series(CA, sex, name)
        require(index["coverage"][CA + "/" + sex] == [1991, 2025])
        high = max(n for n, _ in rows.values())
        years = [y for y, (n, _) in rows.items() if n == high]
        require(len(years) == 1)
        return years[0], high

    y, girls = peak("F", "River")
    other, boys = peak("M", "River")
    require(y == other)
    yield make(CA, "river", "One peak year for River",
               f"In Canada’s 1991–2025 baby name records, River peaked in {y} for both girls and boys. That year, {girls} girls and {boys} boys received the name.",
               "Find the largest published annual count separately in the girls’ and boys’ histories. Leave gaps out of both comparisons.",
               "When did River peak in both Canadian baby name series covering 1991–2025?",
               str(y), ["2001", "2011", "2025"], point(CA, "F", "River", y), point(CA, "M", "River", y))

    jeffrey = series(CA, "M", "Jeffrey")
    count, rank = jeffrey[2025]
    require((count, rank) == series(CA, "M", "Taylor")[2025] and jeffrey[1991][0] == 47 * count)
    yield make(CA, "jeffrey-taylor", "Jeffrey met Taylor at the same rank",
               f"Canada recorded {count} baby boys named Jeffrey and {count} named Taylor in 2025. In 1991, {jeffrey[1991][0]:,} boys were named Jeffrey, exactly 47 times the 2025 count.",
               f"Compare the two boys’ counts and their shared rank of {rank:,} in 2025. Divide Jeffrey’s 1991 count by its 2025 count to get 47.",
               "How many times as many Canadian boys were named Jeffrey in 1991 as in 2025?",
               "47 times", ["7 times", "17 times", "97 times"], point(CA, "M", "Jeffrey", 1991),
               point(CA, "M", "Jeffrey", 2025), point(CA, "M", "Taylor", 2025))

    y, count = peak("F", "Elsa")
    elsa = series(CA, "F", "Elsa")
    require(y == 2014 and count > 2 * elsa[y-1][0])
    yield make(CA, "elsa", "A sharp peak for Elsa",
               f"Canada recorded {elsa[y-1][0]} girls named Elsa in {y-1}, {count} in {y} and {elsa[y+1][0]} in {y+1}. The middle year was its 1991–2025 high.",
               "Find the largest published count for Elsa in the Canadian girls’ series and compare the years on either side. The records do not say why parents chose a name.",
               "In what year did Canada record its highest published count of girls named Elsa in the 1991–2025 series?",
               str(y), ["1994", "2004", "2024"], *(point(CA, "F", "Elsa", t) for t in range(y-1, y+2)))

    summer, autumn = (series(CA, "F", n) for n in ("Summer", "Autumn"))
    lead = autumn[2015][0] - summer[2015][0]
    reverse = summer[2025][0] - autumn[2025][0]
    require(lead > 0 and reverse == lead - 1)
    yield make(CA, "summer-autumn", "Two seasons traded places",
               f"In 2015, Canada recorded {lead} more baby girls named Autumn than Summer. In 2025, Summer led Autumn by {reverse}.",
               "Subtract the smaller count from the larger in each year. Summer and Autumn are first names here. The table does not give the season of birth.",
               "Which girls’ name trailed Autumn by 111 in Canada in 2015 and led it by 110 in 2025?",
               "Summer", ["Winter", "April", "June"], *(point(CA, "F", n, t) for t in (2015, 2025) for n in ("Autumn", "Summer")))

    sophia, sofia, char = [series(CA, "F", n)[2025][0] for n in ("Sophia", "Sofia", "Charlotte")]
    gap = sophia + sofia - char
    require(gap > 0 and later[1] == 1)
    yield make(CA, "sophia-sofia", "What if two spellings counted together?",
               f"Canada counted Sophia and Sofia separately in 2025. Together they totalled {sophia+sofia:,} girls, {gap} more than Charlotte, the top single name.",
               "Add Sophia and Sofia, then subtract Charlotte. This hypothetical sum combines only those two spellings. The published rankings keep them separate.",
               "How many Canadian girls born in 2025 received either Sophia or Sofia as their first name?",
               f"{sophia+sofia:,}", ["1,131", "1,502", "3,131"], *(point(CA, "F", n, 2025) for n in ("Sophia", "Sofia", "Charlotte")))


if __name__ == "__main__":
    run("names", "namewaves", REV, mine)
