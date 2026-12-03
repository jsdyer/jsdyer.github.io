"""Find comparisons within single municipal catalogues in Public Art Atlas."""
from collections import Counter
from urllib.parse import urlencode

from culture_snapshot import card, evidence, run

BASE = "https://coolcode.ca/publicartatlas/"
REVISION = "01c6d2832cae7313271b72082f751d0cfc0f54dc"


def field(row, name):
    return dict(row["d"])[name]


def mine(read):
    index, _ = read("web/data/index.json")
    date = index["retrieved"]
    if date != "2026-12-02":
        raise ValueError("Review publication dates and record claims for this edition")
    groups = {g["name"]: g for g in index["groups"]}

    def city(name):
        group = groups[name]
        rows, url = read("web/data/" + group["file"])
        if len(rows) != group["count"]:
            raise ValueError(name)

        def search(query):
            return BASE + "?" + urlencode({"area": name, "q": query})

        def add(slug, query, *args):
            credit = "City of " + name
            if name == "Toronto":
                credit += " · Open Government Licence – Toronto"
            return dict(card("publicart-" + slug, *args), topic="Municipal public art",
                        record=search(query), source=group["source"], publisher=credit,
                        snapshot=f"Public Art Atlas · {name} municipal catalogue retrieved {date}. "
                        "Locations, credits and dates follow the city’s records for this edition.",
                        input=url)

        return rows, search, add

    rows, search, add = city("Toronto")
    pair = sorted((r for r in rows if "1812" in r["t"]), key=lambda r: int(field(r, "Year")))
    first, last = pair
    if {r["a"] for r in pair} != {"Spadina-Fort York"} or any(field(r, "Type") != "Sculpture" for r in pair):
        raise ValueError("Review Toronto wards")
    a, b = [int(field(r, "Year")) for r in pair]
    yield add("toronto-1812", "1812", "Two monuments to the same war",
              f"Toronto lists two War of 1812 sculptures in Spadina-Fort York. Their catalogue years are {a} and {b}, a gap of {b-a} years.",
              "Find the two titles containing 1812. Check the ward and sculpture type, then subtract the earlier Year from the later Year.",
              "How far apart are the catalogue years for Toronto’s War of 1812 Memorial and Monument to the War of 1812?",
              f"{b-a} years", ["12 years", "50 years", "196 years"],
              [evidence(r["t"], field(r, "Year") + " · " + field(r, "Medium"), search(r["t"])) for r in pair])

    rows, search, add = city("Vancouver")
    titles = ["Queen Victoria Memorial Drinking Fountain", "King Edward VII Fountain"]
    pair = [next(r for r in rows if r["t"] == title) for title in titles]
    a, b = [int(field(r, "Installed")) for r in pair]
    materials = [{m.strip().title() for m in field(r, "Material").split(",")} for r in pair]
    common, = materials[0] & materials[1]
    yield add("royal-fountains", "Fountain", "Two royal fountains in Vancouver",
              f"Vancouver dates the Queen Victoria Memorial Drinking Fountain in Stanley Park to {a}. The King Edward VII Fountain downtown came {b-a} years later.",
              "Compare the Installed fields on the two named fountain records. Both lists of materials include bronze.",
              "Which material appears in both Vancouver’s Queen Victoria Memorial Drinking Fountain and its King Edward VII Fountain?",
              common, ["Granite", "Ceramic", "Concrete"],
              [evidence(r["t"], field(r, "Installed") + " · " + field(r, "Material"), search(r["t"])) for r in pair])

    rows, search, add = city("Saskatoon")
    works = [r for r in rows if r["s"] == "Bill Epp"]
    media = Counter(field(r, "Medium") for r in works)
    other, = [r for r in works if field(r, "Medium") != "Bronze"]
    stone = field(other, "Medium")
    yield add("epp", "Bill Epp", "The exception among Bill Epp’s works",
              f"Of {len(works)} Saskatoon public art records credited to Bill Epp in December 2026, {media['Bronze']} list bronze. "
              f"The exception is {other['t']}, in {stone.lower()}.",
              "Keep the exact artist credit Bill Epp. Group these tour records by the listed medium and inspect the one outside the bronze group.",
              "What medium does Saskatoon list for Bill Epp’s Five Altar Pieces?",
              stone, ["Bronze", "Granite", "Steel"],
              [evidence("Bill Epp · bronze", media["Bronze"], search("Bill Epp")),
               evidence(other["t"], stone, search(other["t"]))])

    rows, search, add = city("Montréal")
    artist = "Paul-Émile Borduas"
    works = [r for r in rows if r["s"] == artist]
    park, = {field(r, "Park") for r in works}
    works.sort(key=lambda r: field(r, "Accession"))
    numbers = [int(field(r, "Accession").split("-")[-1]) for r in works]
    if not all(field(r, "Accession").startswith("1931-IA-PE-") for r in works):
        raise ValueError("Review accession series")
    if numbers != list(range(numbers[0], numbers[-1]+1)):
        raise ValueError("Review Montréal accession sequence")
    yield add("borduas", artist, "Six consecutive catalogue numbers on Mount Royal",
              f"Montréal lists {len(works)} works by {artist} in {park}. Their accession numbers run from "
              f"{numbers[0]:04d} to {numbers[-1]:04d} in the 1931-IA-PE series.",
              "Select the exact artist credit, compare the Park fields and sort the full accession codes. "
              "The sequence describes catalogue numbers and gives no installation order.",
              "Which Montréal park is listed for six Paul-Émile Borduas works with consecutive accession numbers?",
              park, ["Parc Jean-Drapeau", "Parc La Fontaine", "Parc Jarry"],
              [evidence(r["t"], field(r, "Accession"), search(r["t"])) for r in works])

    rows, search, add = city("Fredericton")
    garden = [r for r in rows if r["a"].startswith("Sculpture Garden, Beaverbrook Art Gallery,")]
    works = [r for r in garden if r["s"].startswith("Sorel Etrog ")]
    if {r["t"] for r in works} != {"King and Queen (Cornuti)", "Survivors Are Not Heroes"}:
        raise ValueError("Review the garden pair")
    answer = len(works)
    yield add("beaverbrook", "Beaverbrook Sculpture Garden", "A pair in the Beaverbrook garden",
              f"Of {len(garden)} works in the Beaverbrook sculpture garden on Fredericton’s December 2026 art tour list, "
              f"{answer} are by Sorel Etrog, including King and Queen (Cornuti).",
              "Count records with the Beaverbrook sculpture garden tour location. Among these, count the entries credited to Sorel Etrog.",
              "Which artist does Fredericton credit for both King and Queen (Cornuti) and Survivors Are Not Heroes?",
              "Sorel Etrog", ["André Lapointe", "Elizabeth Frink", "John Greer"],
              [evidence("Garden records", len(garden), BASE + "places/fredericton-beaverbrook-sculpture-garden/"),
               *[evidence(r["t"], r["s"], search(r["t"])) for r in works]])


if __name__ == "__main__":
    run("publicart", "publicartatlas", REVISION, mine)
