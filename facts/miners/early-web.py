"""Compare dated Wayback index matches, independently of current replay availability."""
from datetime import datetime
import json
from urllib.parse import urlencode
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    edition = json.loads(raw)
    rows = {site["id"]: next(r for r in site["lookups"] if r["timestamp"] == "19990101")
            for site in edition["sites"]}
    times = {key: datetime.strptime(row["archived_snapshots"]["closest"]["timestamp"], "%Y%m%d%H%M%S")
             for key, row in rows.items()}

    def source(key):
        return "https://archive.org/wayback/available?" + urlencode({
            "url": rows[key]["url"], "timestamp": rows[key]["timestamp"]})

    assert (times["netscape"] - times["geocities"]).total_seconds() == 1
    assert (datetime(1999, 1, 1).date() - times["chebucto"].date()).days == 20
    assert sum(t.date() == times["chebucto"].date() for t in times.values()) == 4
    cards, add = collection("early-web", "Early web archives", "Internet Archive",
                            source("geocities"), "Wayback availability results · " + edition["checked"])
    method = ("Compare the UTC timestamps returned for January 1, 1999. These are archive capture times. "
              "They cannot date publication or guarantee replay. Later index searches may return different copies.")
    add("second", "ghostlinks/old-web/#one-night", "One second on the early web",
        "Wayback lists captures of GeoCities and Netscape just one second apart on December 12, 1998.",
        method, "How far apart were the GeoCities and Netscape captures shown in Ghost Links?",
        "One second", ["One minute", "One hour", "One day"],
        [(key, times[slug].strftime("%H:%M:%S UTC")) for key, slug in
         [("GeoCities", "geocities"), ("Netscape", "netscape")]])
    cards[-1]["evidence"][1]["url"] = source("netscape")
    add("halifax", "ghostlinks/old-web/#chebucto", "A Halifax homepage before New Year",
        "Asked for Chebucto Community Net on New Year’s Day 1999, Wayback suggested a copy from 20 days earlier.",
        method, "Which date did Wayback suggest for the Halifax network in this lookup?",
        "December 12, 1998", ["December 31, 1998", "January 1, 1999", "January 21, 1999"],
        [("Requested", "1999-01-01"), ("Returned", times["chebucto"].date())])
    cards[-1]["source"] = source("chebucto")
    return cards


if __name__ == "__main__":
    generate("early-web", "ghostlinks", "c46c036b133d4ee5049a59c8165ccb32207b5eb6", "web/examples.json", "002f041986fa074838ea3dafe9c46a0db537e6e1491772f9f21a83903f6db64d", mine)
