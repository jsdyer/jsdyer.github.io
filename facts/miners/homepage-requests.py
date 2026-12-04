"""Count successful public homepage observations in a fixed browser capture."""
import json
from urllib.parse import urlencode

from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(raw)
    assert data["captured_at"] == "2026-12-02T07:02:36Z"
    observed = [row for row in data["records"] if row["status"] == "ok"]
    assert len(observed) == len({row["id"] for row in observed}) == 12
    assert len(data["records"]) == 15
    cards, add = collection(
        "homepage-requests", "Government homepage requests", "CoolCode browser observations",
        "https://coolcode.ca/govtrackercensus/history/", "Public homepages · December 2, 2026",
    )

    def link(service, site):
        params = {
            "kind": "service", "value": service, "from": "2026-12-01T11:32:41Z",
            "to": data["captured_at"], "site": site,
        }
        return "govtrackercensus/history/#" + urlencode(params)

    def sites(service):
        return [row for row in observed if service in row["services"]]

    method = (
        "Count each successfully observed homepage once per matching service signature. "
        "Three of the 15 pages could not be observed. Matches include attempted requests. They cannot establish "
        "what a provider retained or what happens after signing in."
    )
    tag = sites("Google Tag Manager / Google tag")
    analytics = sites("Google Analytics")
    assert (len(tag), len(analytics)) == (6, 2)
    add(
        "tags", link("Google Analytics", "ns-archives"), "Two ways to count Google requests",
        "On December 2, 2026, six of 12 observed government homepages matched a Google tag signature. Two matched the separate Google Analytics signature.",
        method, "How many of the 12 observed homepages matched the Google Analytics signature on December 2?",
        "2", ["6", "12", "15"],
        [("Successful observations", len(observed)), ("Google tag matches", len(tag)),
         ("Google Analytics matches", ", ".join(row["title"] for row in analytics))],
    )
    adobe = sites("Adobe data collection")
    assert {r["id"] for r in adobe} == {"canada", "statistics-canada", "border-services"}
    add(
        "adobe", link("Adobe data collection", "canada"), "Adobe requests on three public homepages",
        "The December 2, 2026 check matched Adobe data collection requests on Canada.ca, Statistics Canada and the Canada Border Services Agency homepage.",
        method, "Which homepage matched the Adobe data collection signature alongside Canada.ca and Statistics Canada?",
        "Canada Border Services Agency", ["Bank of Canada", "BC Parks", "Nova Scotia Archives"],
        [(row["title"], "Adobe data collection request observed") for row in adobe],
    )
    return cards


if __name__ == "__main__":
    generate("homepage-requests", "govtrackercensus", "f5a716871efed3f5ea914d59b05653c1ffbc4b62",
             "data/current.json", "1827e7cbe918d49f711ad6b6a122a8328e89474b4391bc10c4d7b3b1e98ca4df", mine)
