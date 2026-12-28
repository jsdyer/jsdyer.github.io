"""Build secondary evidence for Canada by Year. See docs/old-web-canada.md."""
from pathlib import Path
from urllib.request import urlopen
import argparse
import json
import re

PERIOD = (1948, 2026)
DATA = Path(__file__).resolve().parents[2] / "assets/old-web/data"
# Public CoolCode source snapshots. Only the stated JSON paths are read.
REVS = {
    "firstonline": "ebc01bc5ae58d39f0b02308864fe5da4c6eaa097",
    "browserwars": "8d646e647032af8e403288578428fcfd7f7ea276",
    "bbsatlas": "86c07bd61ad666ecc5294e6925a634b690b59fc2",
    "sharewareshelf": "7535dc3b14ac7b19a0209857871046891133fe74",
    "webhistory": "98687e448bb22ecfe66bd3038056d9fdd6702f81",
    "internetbills": "eddf68fcfe5749122d4e21c2e37faf06cf10f5a5",
    "retrocomputerstore": "ecb5bc283639f6c5b468ddf6144e180bf190136c",
    "streaminghistory": "7c6d2eb17827ea86125f63f18530f4e1787e07cf"
}
INDICATORS = {
    "itu": ("IT.NET.USER.ZS", 1990, "People using the internet", "%",
            "Share of the population. ITU estimates cover use from any location. Definitions and methods can change."),
    "fixed": ("IT.NET.BBND.P2", 1998, "Fixed broadband", " per 100",
              "Fixed broadband subscriptions per 100 people. A line can serve several users."),
    "mobile": ("IT.CEL.SETS.P2", 1985, "Mobile phones", " per 100",
               "Mobile cellular subscriptions per 100 people, including voice plans. A person may have several."),
    "landlines": ("IT.MLT.MAIN.P2", 1960, "Fixed telephones", " per 100",
                  "Fixed telephone subscriptions per 100 people. This measures telephone infrastructure only."),
}
FILES = ["Heart of Darkness", "Call of the Wild", "GIF Tool", "Darts Scorepad", "NetTime",
         "ICQ", "Web Grabber", "ChatIRC", "WinZip Self-Extractor", "Trillian", "ICQ Pro", "Winamp"]
MUSIC = {"hmv-digital": "HMV Canada", "cbc-launch": "CBC", "spotify-canada": "Spotify",
         "videotron-launch": "CRTC", "videotron-decision": "CRTC", "youtube-canada": "YouTube",
         "stingray-free": "Stingray", "spotify-daylist": "Spotify", "spotify-video": "Spotify"}


def build(read, wdi):
    stats = []
    for key, (code, first, label, unit, suffix) in INDICATORS.items():
        url = f"https://api.worldbank.org/v2/country/CAN/indicator/{code}?format=json&per_page=100"
        meta, rows = wdi(key, url)
        assert len(rows) == meta["total"] and all(
            row["countryiso3code"] == "CAN" and row["indicator"]["id"] == code for row in rows)
        values = {r["date"]: r["value"] for r in reversed(rows)
                  if first <= int(r["date"]) <= PERIOD[1] and r["value"] is not None}
        assert str(first) in values and "2024" in values
        stats.append(dict(key=key, label=label, unit=unit, suffix=suffix, values=values, api=url,
                          source="ITU via World Bank · " + code, revision=meta["lastupdated"],
                          url=f"https://data.worldbank.org/indicator/{code}?locations=CA"))
    nodes = read("bbsatlas", "data/nodes.json")
    codes = read("bbsatlas", "data/settings.json")["board"]["canada"]
    places = [x for x in nodes["series"]
              if (x["group"] == "city" and re.search(r", (AB|BC|MB|NB|NL|NS|NT|NU|ON|PE|QC|SK|YT)$", x["label"]))
              or (x["group"] == "area" and x["id"][4:] in codes)]
    directory = dict(dates=nodes["dates"], places=places, url=nodes["source"])
    offers = read("internetbills", "data/settings.json")
    # Prefer the historical bands until 2023. Never compare unlike service levels.
    bills = {}
    for edition, level, year, area, cents in read("internetbills", "data/prices.json"):
        if (area != "Canada" or edition != ("archive" if year <= 2023 else "fixed")
                or cents is None or year > PERIOD[1]):
            continue
        study = "2023" if edition == "archive" else "2025"
        bills.setdefault(year, dict(edition=edition, study=study, url=offers["sources"][study],
                                    rows=[]))["rows"].append([level, offers["bands"][edition][level-1], cents])
    devices = {}
    for x in read("retrocomputerstore", "data/machines.json"):
        if "CAD" in x["prices"]:
            price, url = x["prices"]["CAD"]
            devices.setdefault(x["year"], []).append(dict(name=x["name"], price=price, url=url,
                    source=x["publisher"], model=x["id"], approx=x["approx"]))
    music = []
    for e in read("streaminghistory", "data/events.json"):
        if e["id"] in MUSIC and e["market"] == "Canada":
            music.append(dict(year=int(e["date"][:4]), kind="culture", title=e["title"], body=e["detail"],
                              source=MUSIC[e["id"]] + " · " + e["date"], url=e["sources"][0],
                              more="/formatshift/streaminghistory/#event=" + e["id"], action="Open Streaming History"))
    assert len(music) == len(MUSIC)
    sales = read("firstonline", "data/connections.json")["series"]["buy"]
    browsers = {}
    for family, b in read("browserwars", "data/compat.json")["browsers"].items():
        for v, date, _ in b["versions"]:
            if date and int(date[:4]) <= PERIOD[1]:
                browsers.setdefault(date[:4], {})[family] = [b["name"] + " " + v, date, family + "-" + v]
    edition = "2026-12-24"
    titles = read("sharewareshelf", "data/" + edition + ".json")
    files = read("sharewareshelf", "data/files-" + edition + ".json")
    assert edition == titles["edition"] == files["edition"]
    packages = {}
    for y, title in enumerate(FILES, 1993):
        item, _, date, _ = next(x for x in titles["items"] if x[1] == title and x[2][:4] == str(y))
        name, size = titles["files"].get(item) or files["files"][item][0]
        assert [name, size] in files["files"][item] and size > 0
        packages[y] = dict(item=item, title=title, date=date, file=name, size=size, edition=edition)
    pages = {}
    series = read("webhistory", "data.json")["metrics"]["bytesTotal"]
    for date, (desktop, _) in sorted(series["rows"].items()):
        if desktop and desktop[2] and int(date[:4]) <= PERIOD[1]:
            pages[date[:4]] = dict(date=date, kb=desktop[2])
    return dict(itu=stats, directory=directory, bills=bills, devices=devices, music=music, sales=sales,
                browsers=browsers, packages=packages, pages=pages, pageSource=series["source"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, required=True, help="Existing files are reused")
    opts = ap.parse_args()

    def fetch(path, url):
        dest = opts.cache / path
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            with urlopen(url, timeout=60) as response:
                content = response.read()
            json.loads(content)
            dest.write_bytes(content)
        return json.loads(dest.read_bytes())

    def read(repo, path):
        return fetch(repo + "/" + path, f"https://raw.githubusercontent.com/jsdyer/{repo}/{REVS[repo]}/web/{path}")

    result = build(read, lambda k, u: fetch(k + ".json", u))
    (DATA / "canada.json").write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
                                      encoding="utf-8")


if __name__ == "__main__":
    main()
