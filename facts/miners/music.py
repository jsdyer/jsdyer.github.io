"""Reproduce CanCon Atlas comparisons from the CRTC music selections snapshot."""
from collections import Counter
import gzip
import json
from urllib.parse import urlencode
from _bench_snapshot import generate

REV = "6af6412d78989820e4b103da4af8cfdf4fb7731f"
SHA = "20229bb99ad65cfed4e432048091bf9b3cfe6c5dc57a46ac2f37c9f607296f32"
SOURCE = "https://open.canada.ca/data/en/dataset/086cf10b-d8d3-4c11-8bc2-60b4769d50db"
EDITION = "2026-10-22"


def mine(raw):
    data = json.loads(gzip.decompress(raw))
    numbers = {id(r): i for i, r in enumerate(data, 2)}
    rows = []

    def proof(r, label, value, q="", **filters):
        number = numbers[id(r)]
        url = "https://coolcode.ca/cancon-atlas/?" + urlencode(
            dict(q=q, **filters, edition=EDITION, row=number))
        return dict(label=label, value=f"{value}. Example CSV row {number} · {r[4]}", url=url)

    def add(key, title, fact, question, answer, others, method, evidence):
        rows.append(dict(id="music-"+key, topic="Canadian music", title=title, fact=fact,
                         question="In the October 2026 CRTC music database, "+question,
                         answer=answer, options=[answer, *others], method=method,
                         evidence=evidence, record=evidence[0]["url"], source=SOURCE,
                         publisher="Canadian Radio-television and Telecommunications Commission",
                         snapshot=f"CanCon Atlas · CRTC Canadian Music Selections Database · {EDITION} · "
                                  f"{len(data):,} rows. A title can appear many times. Counts describe this edition only."))

    anka = [r for r in data if r[1] == "Paul Anka"]
    titles = Counter(r[0] for r in anka)
    assert len(titles) == 3 and titles.most_common(1)[0][0] == "DIANA"
    add("anka", "Thousands of entries, three titles",
        f"The October 2026 CRTC music database lists Paul Anka {len(anka):,} times under just three titles. “Diana” alone takes up {titles['DIANA']:,} rows.",
        f"how many different titles account for all {len(anka):,} rows credited to Paul Anka?",
        str(len(titles)), ["17", "42", "128"],
        "Match the exact artist credit Paul Anka and count rows by title. Different recording codes can share a title.",
        [proof(next(r for r in anka if r[0] == t), t.title(), f"{n:,} rows", "Paul Anka "+t)
         for t, n in titles.most_common()])

    folk = "32 - Folk and folk-oriented"
    group = [r for r in data if r[8] == folk]
    counts = Counter(r[1] for r in group)
    assert counts == {"La Bottine Souriante": 10, "Great Big Sea": 1}
    add("folk", "Two acts share the folk shelf",
        f"La Bottine Souriante accounts for {counts['La Bottine Souriante']} of the {len(group)} folk entries in the October 2026 CRTC music database. Great Big Sea has the other one.",
        "which act shares the folk subcategory with Great Big Sea?",
        "La Bottine Souriante", ["Beau Dommage", "Les Cowboys Fringants", "The Band"],
        "Select subcategory 32 and group by artist credit. This narrow category covers only the selections filed there by the CRTC.",
        [proof(next(r for r in group if r[1] == a), a, f"{n} of {len(group)} rows", genre=folk)
         for a, n in counts.most_common()])

    def seconds(r):
        minutes, secs = map(int, r[6].split(":"))
        return 60*minutes + secs

    first, second, third = sorted(data, key=seconds, reverse=True)[:3]
    assert seconds(first) > seconds(second) > seconds(third)
    assert (first[0], second[0]) == ("THE PUSHER", "AMERICAN WOMAN")
    add("longest", "A song past the twenty-minute mark",
        f"At {first[6]}, Steppenwolf’s “The Pusher” has the longest listed duration in the October 2026 CRTC music database. “American Woman” comes next at {second[6]}.",
        "which title has the longest listed duration?",
        "The Pusher", ["American Woman", "Oowatanite", "Silence"],
        "Convert the listed minutes and seconds to seconds and rank individual rows. Other entries for the same title can have different durations.",
        [proof(r, r[0].title()+" · "+r[1], r[6]+" listed duration", r[0]+" "+r[1]) for r in (first, second)])

    song = [r for r in data if r[:2] == ["COMPLICATED", "Avril Lavigne"]]
    flags = Counter(r[2] for r in song)
    assert set(flags) == {"Yes", "No"}
    add("complicated", "It really is complicated",
        f"The October 2026 CRTC database marks {flags['Yes']} entries for Avril Lavigne’s “Complicated” as Canadian content and {flags['No']} as non-Canadian.",
        "how many of the "+str(len(song))+" Avril Lavigne “Complicated” entries are marked Canadian?",
        str(flags["Yes"]), ["0", "28", "56"],
        "Match title and artist, then count the Canadian-content field. The flag applies to each selection. These rows do not explain the decisions.",
        [proof(next(r for r in song if r[2] == flag), "Canadian content · "+flag, f"{n} rows",
               "Avril Lavigne Complicated", cancon=flag) for flag, n in flags.items()])

    country = "22 - Country and country-oriented"
    group = [r for r in data if r[8] == country]
    ranks = Counter(r[1] for r in group).most_common(2)
    (artist, n), (_, runner) = ranks
    assert artist == "Shania Twain" and n > runner and n*4 > len(group)
    add("country", "A quarter of the country shelf",
        f"Shania Twain has more than a quarter of the country entries in the October 2026 CRTC music database, with {n} of {len(group):,} rows.",
        "whose name appears most often as the artist credit in the country subcategory?",
        artist, ["Anne Murray", "Dallas Smith", "High Valley"],
        f"Select subcategory 22, rank exact artist credits and divide the largest count by all country rows. The share is {100*n/len(group):.1f}%.",
        [proof(next(r for r in group if r[1] == a), a, f"{count} of {len(group):,} rows", a, genre=country)
         for a, count in ranks])

    sugar = [r for r in data if r[:2] == ["SUGAR SUGAR", "Archies"]]
    genres = Counter(r[8] for r in sugar)
    assert genres == {"21 - Pop, rock and dance": 498, "34 - Jazz and blues": 1}
    add("sugar", "Where did the last Sugar Sugar go?",
        f"Of {len(sugar)} entries by the Archies for “Sugar Sugar” in the October 2026 CRTC database, all but one fall under pop, rock and dance. That one is under jazz and blues.",
        "which category holds the lone Archies “Sugar Sugar” entry outside pop, rock and dance?",
        "Jazz and blues", ["Country", "Acoustic", "Folk"],
        "Match the title and artist, then count subcategories. The unusual label is reproduced as filed.",
        [proof(next(r for r in sugar if r[8] == g), g, f"{count} of {len(sugar)} entries", "Archies Sugar Sugar", genre=g)
         for g, count in reversed(genres.most_common())])

    dion = [r for r in data if r[1] == "CELINE DION"]
    languages = Counter(r[3] for r in dion)
    assert set(languages) == {"English", "French", ""} and languages[""] == 1
    gap = languages["English"] - languages["French"]
    assert gap > 0
    add("dion", "Céline Dion in two languages",
        f"The October 2026 CRTC database lists {languages['English']} English and {languages['French']} French entries under the name Céline Dion. One more has no majority language listed.",
        "by how many rows does English lead French under the exact artist credit CELINE DION?",
        str(gap), ["1", "10", "40"],
        "Use only the exact credit CELINE DION and group by majority language. Subtract French from English, leaving the blank out of both counts.",
        [proof(next(r for r in dion if r[3] == lang), lang or "Unspecified", f"{n} of {len(dion)} entries",
               "Celine Dion", lang=lang or "Unspecified") for lang, n in languages.most_common()])

    silence = [r for r in data if r[:2] == ["SILENCE", "Delerium"]]
    timed = sorted((r for r in silence if seconds(r)), key=seconds)
    lo, hi = timed[0], timed[-1]
    mins, secs = divmod(seconds(hi)-seconds(lo), 60)
    gap = f"{mins}:{secs:02d}"
    add("silence", "How long is Silence?",
        f"In the October 2026 CRTC database, the shortest timed entry for Delerium’s “Silence” lasts {lo[6]}. The longest runs {mins} minutes and {secs} seconds longer at {hi[6]}.",
        "how far apart are the shortest and longest positive durations for Delerium’s “Silence” (minutes and seconds)?",
        gap, ["01:11", "05:42", "11:34"],
        f"Keep the {len(timed)} of {len(silence)} matching rows with duration above 00:00. Subtract the shortest listed duration from the longest.",
        [proof(r, label, r[6]+" listed duration", "Delerium Silence") for label, r in [("Shortest positive", lo), ("Longest", hi)]])

    woman = [r for r in data if r[0] == "AMERICAN WOMAN"]
    acts = Counter(r[1] for r in woman)
    assert set(acts) == {"Guess Who", "Lenny Kravitz"} and all(r[2] == "Yes" for r in woman)
    add("american-woman", "American Woman counts as Canadian",
        f"All {len(woman)} “American Woman” entries in the October 2026 CRTC database count as Canadian content, including {acts['Lenny Kravitz']} credited to Lenny Kravitz.",
        "which act shares the title “American Woman” with the Guess Who and also has every entry for it marked Canadian?",
        "Lenny Kravitz", ["Steppenwolf", "Rush", "The Band"],
        "Keep the exact title AMERICAN WOMAN, group by artist credit and check the Canadian-content field on every row.",
        [proof(next(r for r in woman if r[1] == a), a, f"All {n} entries marked Canadian", "American Woman "+a)
         for a, n in acts.items()])
    return rows


if __name__ == "__main__":
    generate("music", "cancon-atlas", REV, "web/data/recordings.json.gz", SHA, mine)
