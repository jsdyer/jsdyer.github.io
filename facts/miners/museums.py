"""Reproduce Museum Atlas findings from the named CHIN survey export."""
import json

from _bench_snapshot import generate

REVISION = "4844bc3a4218e203fec4fde1fe2e4e003645c5cc"
DIGEST = "795b2e59f6670d45cdc4d5f5cd61f92e33ca7999377e7953644be5a3fa97ea56"
BASE = "https://coolcode.ca/museumatlas/"


def mine(raw):
    data = json.loads(raw)
    source = data["source"]
    records = {r["id"]: r for r in data["records"]}
    subjects = set().union(*(r["disciplines"] for r in records.values()))
    if len(records) != len(data["records"]) or subjects != set("ABCDEFGHI"):
        raise ValueError("Review the survey identifiers and discipline codes")
    rows = []

    def cell(label, value, path):
        return dict(label=label, value=value, url=BASE + path)

    def add(key, title, fact, method, question, answer, others, evidence):
        rows.append(dict(id="museums-" + key, topic="Museums and heritage", title=title,
                         fact=fact, method=method, question=question, answer=answer,
                         options=[answer, *others], evidence=evidence, record=evidence[0]["url"],
                         source=source["catalogue"], publisher=source["publisher"],
                         snapshot="Museum Atlas · CHIN observations in 2022–23 · retrieved "
                         + source["retrieved"][:10]))

    def institution(code, name, slug=None, *, tags=False):
        row = records[code]
        path = f"institutions/{slug}/" if slug else "?q=" + code
        value = (f'{len(row["disciplines"])} subjects' if tags
                 else f'{row["onlineRecords"]:,} online records')
        return cell(f'{name} · {row["observed"]}', value, path)

    broad = {k for k, r in records.items() if len(r["disciplines"]) >= 8}
    full = [k for k, r in records.items() if set(r["disciplines"]) == subjects]
    if broad != {"MUSE0349", "MUSE0473", "MUSE0670"} or full != ["MUSE0473"]:
        raise ValueError("Review institutions spanning eight or nine subjects")
    breadth = [institution("MUSE0473", "Library and Archives Canada", tags=True),
               institution("MUSE0670", "PEI Museum and Heritage Foundation",
                           "pei-museum-and-heritage-foundation", tags=True),
               institution("MUSE0349", "Glenbow", tags=True)]
    tags = ("Count the distinct discipline codes on each survey row. CHIN grouped the Ontario "
            "and Quebec operations of Library and Archives Canada in one row. A tag describes "
            "a subject and says nothing about collection size.")
    add("all-nine", "One institution in every subject",
        f"Only Library and Archives Canada appeared in all nine subjects in the 2022–23 museum survey of {len(records):,} institutions.",
        tags, "Which institution covered all nine subjects in Canada’s 2022–23 museum survey?",
        "Library and Archives Canada", ["Royal Ontario Museum", "Glenbow", "Royal BC Museum"],
        breadth + [cell("Full survey", f"{len(records):,} institutions", "data/survey.json")])
    add("island", "Eight subjects on Prince Edward Island",
        f"Canada’s 2022–23 museum survey put the PEI Museum and Heritage Foundation in eight of nine subjects, a breadth matched or exceeded by just {len(broad)-1} other entries.",
        tags, "How many of the nine survey subjects did the PEI Museum and Heritage Foundation cover in 2022?",
        str(len(records["MUSE0670"]["disciplines"])), ["2", "4", "6"], breadth[1:] + breadth[:1])

    counts = ("CHIN counted online records on institutions’ own websites. Some counts were rounded. "
              "These observations exclude shared discovery portals and cannot measure physical holdings.")
    def count(code):
        return records[code]["onlineRecords"]

    a, b = count("MUSE1261"), count("MUSE1329")
    add("biodiversity", "Two large natural science catalogues",
        f"In 2022, Canada’s museum survey logged about {a-b:,} more online records at UBC’s Beaty Biodiversity Museum than at the Canadian Museum of Nature.",
        "Subtract the October count for the Canadian Museum of Nature from the September Beaty count. " + counts,
        "Roughly how far apart were the Beaty and Canadian Museum of Nature online record counts in the 2022 survey?",
        f"{a-b:,}", ["2,135", "213,500", "1,450,000"],
        [institution("MUSE1261", "Beaty Biodiversity Museum"),
         institution("MUSE1329", "Canadian Museum of Nature", "canadian-museum-of-nature")])
    rooms = count("MUSE1310")
    add("rooms", "A quarter of a million at The Rooms",
        f"In June 2022, researchers counted about {rooms:,} online records at The Rooms in Newfoundland and Labrador for Canada’s museum survey.",
        "Read the online record count for The Rooms, survey ID MUSE1310. " + counts,
        "About how many online records did the June 2022 survey list for The Rooms?",
        f"{rooms:,}", ["2,500", "25,000", "2,500,000"],
        [institution("MUSE1310", "The Rooms", "the-rooms"),
         cell("Survey row", "MUSE1310 · searchable collection", "?q=MUSE1310")])
    a, b = count("MUSE0099"), count("MUSE1321")
    add("dawson", "From Dawson City to Pier 21",
        f"In 2022, Canada’s museum survey listed about {a:,} online records for Dawson City Museum in Yukon and {b:,} for Pier 21 in Halifax.",
        "Compare the June observation for Dawson City with the October observation for Pier 21. " + counts,
        "Which Yukon museum did the 2022 survey list with about 10,000 online records, close to Pier 21’s count?",
        "Dawson City Museum", ["Yukon Transportation Museum", "Yukon Arts Centre", "Old Log Church Museum"],
        [institution("MUSE0099", "Dawson City Museum", "dawson-city-museum"),
         institution("MUSE1321", "Canadian Museum of Immigration at Pier 21", "pier-21")])

    regions = {"ON": "Ontario", "QC": "Quebec", "BC": "British Columbia",
               "SK": "Saskatchewan", "AB": "Alberta"}
    grouping = ("Count each surveyed institution once if it has the named discipline, then group "
                "by province or territory. Institutions can have several subjects. The counts "
                "cover only institutions in the survey.")
    def compare(code, slug, first, second):
        path = "subjects/" + slug + "/"
        cells, values = [], []
        for region in (first, second):
            n = sum(code in r["disciplines"] and r["region"] == region for r in records.values())
            cells.append(cell(regions[region], f"{n} institutions", path))
            values.append(n)
        return values[0], values[1], cells

    a, b, evidence = compare("A", "archaeology", "ON", "QC")
    total = sum("A" in r["disciplines"] for r in records.values())
    add("archaeology", "Archaeology across two provinces",
        f"Ontario and Quebec together accounted for {a+b} of the {total} institutions tagged for archaeology in Canada’s 2022–23 museum survey.",
        grouping + " Add Ontario and Quebec and compare with the national archaeology total.",
        "How many of the surveyed archaeology institutions were in Ontario and Quebec combined in 2022–23?",
        str(a+b), ["19", "34", "72"],
        evidence + [cell("Canada", f"{total} institutions", "subjects/archaeology/")])
    a, b, evidence = compare("D", "fine-arts", "BC", "QC")
    add("fine-arts", "A close count in fine arts",
        f"Just one institution separated British Columbia ({a}) and Quebec ({b}) in the fine arts category of Canada’s 2022–23 museum survey.",
        grouping, "How far apart were the BC and Quebec fine arts institution counts in Canada’s 2022–23 museum survey?",
        str(abs(a-b)), ["8", "17", "29"], evidence)
    a, b, evidence = compare("I", "social-and-community-studies", "SK", "AB")
    totals = [sum(r["region"] == region for r in records.values()) for region in ("SK", "AB")]
    if totals[0] != totals[1]:
        raise ValueError("Review Prairie survey totals")
    add("prairies", "Two Prairie provinces of equal survey size",
        f"Canada’s 2022–23 museum survey covered {totals[0]} institutions each in Saskatchewan and Alberta. Social and community studies appeared at {a} and {b}, respectively.",
        grouping + " Count all rows in each province separately for the overall totals.",
        "How many institutions did Canada’s 2022–23 museum survey cover in each of Saskatchewan and Alberta?",
        str(totals[0]), ["96", "144", "288"], evidence + [
            cell(regions[region] + " · all subjects", f"{n} institutions", "?region=" + region)
            for region, n in zip(("SK", "AB"), totals)])

    parts = [sum(r["surveyType"] == t for r in records.values()) for t in ("A", "C")]
    n = sum(parts)
    add("search", "Who could search the collection?",
        f"Canada’s 2022–23 museum survey found searchable collections or samples on just {n} of {len(records):,} institutions’ own websites.",
        "Add CHIN’s searchable sample (A) and searchable collection (C) counts, then divide by all "
        "survey rows, including institutions without a website. Shared portals were outside this measure.",
        "About what share of institutions in Canada’s 2022–23 museum survey offered a searchable sample or collection on their own site?",
        f"{n/len(records):.0%}", ["29%", "51%", "73%"],
        [cell("Searchable sample or collection", f"{n} institutions", "?access=survey-searchable"),
         cell("All surveyed institutions", f"{len(records):,}", ""),
         cell("Survey types A and C", f"{parts[0]} samples and {parts[1]} collections", "data/survey.json")])
    return rows


if __name__ == "__main__":
    generate("museums", "museumatlas", REVISION, "web/data/survey.json", DIGEST, mine)
