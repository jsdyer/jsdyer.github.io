"""Browser checks against public CoolCode deployments. No data collection or user accounts."""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import parse_qs, urljoin, urlsplit


def riverpulse(page, expect):
    """Open WaterNSW, choose a month and check a dam’s percentage and megalitres against the saved observation."""
    page.locator('a[href$="nsw/"]').first.click()
    expect(page.locator('#month option')).to_have_count(12)
    sample = page.evaluate("() => fetch('../nsw.json',{mode:'same-origin',credentials:'omit'}).then(r=>r.json())")
    # Pick an observed month, never turn a gap in a rolling window into zero.
    start = date.fromisoformat(sample["start"])
    periods = [date(start.year + m // 12, m % 12 + 1, 1).isoformat()
               for m in range(start.month-1, start.month+23)]
    site, month, ml, pct = next(r for r in sample["rows"] if r[1] in periods[12:] and None not in r)
    page.select_option("#month", str(periods.index(month)-12))
    card = page.locator("#sites article").filter(has_text="ID "+site)
    expect(card.locator("strong")).to_have_text(f"{pct:,.2f}".rstrip("0").rstrip(".")+"%")
    page.click("#volume")
    expect(card.locator("strong")).to_have_text(f"{ml:,.2f}".rstrip("0").rstrip(".")+" ML")


def census_lens(page, expect):
    """Check the age share in two Polish municipalities, then verify Yokohama’s population and household changes against Japan’s census."""
    page.locator('a[href$="poland/"]').first.click()
    expect(page.locator("#cards .big")).to_have_count(2)
    page.select_option("#metric","total")
    totals = [int(x.replace(",","")) for x in page.locator("#cards .big").all_text_contents()]
    row = page.locator("#series tr.selected td")
    expect(row).to_have_text([f"{n:,}" for n in totals])
    page.select_option("#metric","olderCount")
    aged = [int(x.replace(",","")) for x in row.all_text_contents()]
    page.select_option("#metric","older")
    assert len(aged)==len(totals)==2 and len(set(totals))==2
    for i, (over, total) in enumerate(zip(aged, totals)):
        assert 0 < over < total
        assert abs(float(row.nth(i).inner_text().rstrip("%"))-100*over/total) <= 0.050001
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.go_back(wait_until="domcontentloaded")
    page.locator('a[href$="japan/"]').first.click()
    expect(page.locator("#cards")).to_contain_text("Fukuoka-shi")
    page.fill("#find-a", "14100")
    expect(page.locator("#a")).to_have_value("14100")
    expect(page.locator("#cards")).to_contain_text("Yokohama-shi")
    sample = page.evaluate("() => fetch('../data/japan.json',{mode:'same-origin',credentials:'omit'}).then(r=>r.json())")
    city = next(p for p in sample["places"] if p["id"] == "14100")
    assert city["populationChange"] < 0 < city["householdsChange"]
    figures = [f'{city[key] + city[key + "Change"]:,}' for key in ("population", "households")]
    expect(page.locator("#cards article").first.locator(".big")).to_have_text(figures)
    assert parse_qs(urlsplit(page.url).query)["a"] == ["14100"]


def chargegaps(page, expect):
    """Count unique Open Charge Map IDs within 5 km of Walnut Grove and check the overlap between the two dated editions."""
    page.locator('a[href="#langley"]').first.click()
    expect(page.locator("#langley-details")).to_be_visible(timeout=15000)
    page.select_option("#langley-point", "2")
    page.select_option("#langley-radius", "5")
    expect(page.locator("#langley-centre")).to_contain_text("49.1750")
    expect(page.locator("#langley-status")).to_contain_text("OCM IDs in both circles", timeout=15000)
    expect(page.locator("#langley-afdc")).to_have_text(re.compile(r"^\d+$"), timeout=15000)
    api, country = (int(page.inner_text("#langley-" + key)) for key in ("api", "country"))
    links = page.locator("#langley-results a")
    ids = links.evaluate_all("rows => rows.map(a => a.href)")
    assert len(ids) == len(set(ids)) > 0
    assert all(re.fullmatch(r"https://openchargemap.org/site/poi/details/\d+", link) for link in ids)
    overlap = api + country - len(ids)
    assert 0 <= overlap <= min(api, country)
    page.select_option("#langley-match", "both")
    expect(links).to_have_count(overlap)
    expect(page.locator("#langley-status")).to_contain_text(f"{overlap} OCM IDs in both circles")


def inflation_basket(page, expect):
    """Compare Canadian and Mexican price changes over the same twelve months and then just one month, using each country’s own index."""
    page.locator('a[href$="mexico/"]').first.click()
    page.select_option("#to", "2026-11")
    for start, size in (("2025-11", 13), ("2026-10", 2)):
        page.select_option("#from", start)
        rows = page.locator("#history tbody tr")
        expect(rows).to_have_count(size)
        first, last = (row.locator("th, td").all_text_contents() for row in (rows.first, rows.last))
        assert first[0] == start and last[0] == "2026-11"
        for i, country in enumerate(("ca", "mx"), 1):
            change = 100 * (float(last[i]) / float(first[i]) - 1)
            displayed = float(page.inner_text(f"#{country}-rate").rstrip("%"))
            assert abs(displayed - change) <= 0.005001


def airpair(page, expect):
    """Count paired PM2.5 hours for Zuoying and Langley, then match a Washington ZIP to its saved AirNow reporting area."""
    page.locator('a[href$="taiwan/"]').first.click()
    page.select_option("#tw-site", "kaohsiung")
    expect(page.locator("#tw-heading")).to_contain_text("Zuoying")
    table = page.locator("#tw-rows tr")
    expect(table).to_have_count(72)
    page.select_option("#tw-day", "2")
    expect(table).to_have_count(24)
    rows = table.evaluate_all("rows => rows.map(row => [...row.cells].map(c => c.textContent))")
    assert len({row[0] for row in rows}) == 24
    paired = [r for r in rows if r[2] != "—" and r[4] != "—"]
    expect(page.locator("#tw-count")).to_have_text(f"{len(paired)} of 24")
    for column, target in ((2, "#tw-mean"), (4, "#bc-mean")):
        if paired:
            mean = sum(float(r[column]) for r in paired) / len(paired)
            assert abs(float(page.inner_text(target).split()[0]) - mean) <= 0.100001
        else:
            expect(page.locator(target)).to_have_text("—")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.go_back(wait_until="domcontentloaded")
    with page.expect_response(lambda r: urlsplit(r.url).path == "/airpair/data/airnow.json") as response:
        page.locator('a[href$="airnow/"]').first.click()
    doc = response.value.json()
    field = page.locator("#an-zip")
    if doc["status"] != "ok" or doc["directoryStatus"] != "ok":
        expect(page.locator("#an-status.alert")).to_be_visible()
    if not doc["sample"]:
        assert doc["directoryStatus"] != "ok"
        expect(field).to_be_disabled()
        expect(page.locator("#an-area")).to_have_text("Directory unavailable")
        return
    areas = doc["sample"]["areas"]
    expect(page.locator("#an-status")).to_contain_text(f"{len(areas)} ZIP codes")
    expect(field).to_be_enabled()
    field.fill("00000")
    expect(page.locator("#an-open")).to_be_hidden()
    for code in dict.fromkeys((min(areas), max(areas))):
        field.fill(code)
        expect(page.locator("#an-area")).to_have_text(areas[code])
        neighbours = sorted(z for z, name in areas.items() if name == areas[code])
        expect(page.locator("#an-codes")).to_have_text(" · ".join(neighbours))
        link = page.locator("#an-open")
        expect(link).to_be_visible()
        target = urlsplit(link.get_attribute("href"))
        assert target.scheme == "https" and target.netloc == "www.airnow.gov"
        assert parse_qs(target.query) == {"city": [areas[code]], "state": ["WA"], "country": ["USA"]}


def datasetexplorer(page, expect):
    """Find a Singapore dataset by its public ID, verify its source link and clear the filter to restore the catalogue."""
    with page.expect_response(lambda r: urlsplit(r.url).path == "/datasetexplorer/singapore.json") as response:
        page.locator('a[href$="singapore/"]').first.click()
    doc = response.value.json()
    expect(page.locator("#sg-status")).to_contain_text(doc["checkedAt"][:16].replace("T", " "))
    if doc["status"] != "ok":
        expect(page.locator("#sg-status.alert")).to_be_visible()
    if not doc["sample"]:
        assert doc["status"] != "ok"
        expect(page.locator("#sg-results article")).to_have_count(0)
        return
    rows = doc["sample"]["datasets"]
    count = len(rows)
    row = rows[-1]
    page.fill("#sg-query", row["id"])
    expect(page.locator("#sg-count")).to_have_text(f"1 of {count} datasets")
    result = page.locator("#sg-results article")
    expect(result).to_have_count(1)
    expect(result.locator(".sg-id")).to_have_text(row["id"])
    link = result.locator("a.sg-title")
    expect(link).to_have_text(row["title"] + " ↗")
    expect(link).to_have_attribute("href", f'https://data.gov.sg/datasets/{row["id"]}/view')
    expect(result.locator("summary")).to_contain_text(row["updated"][:10])
    assert parse_qs(urlsplit(page.locator("#sg-share").get_attribute("href")).fragment) == {"q": [row["id"]]}
    page.click("#sg-clear")
    expect(page.locator("#sg-query")).to_have_value("")
    expect(page.locator("#sg-count")).to_have_text(f"{count} of {count} datasets")


def researchledger(page, expect):
    """Compare two saved CiNii Research searches by record ID and verify the links for records shared by both."""
    with page.expect_response(lambda r: urlsplit(r.url).path == "/researchledger/data/cinii.json") as response:
        page.click("#cinii-show")
    doc = response.value.json()
    expect(page.locator("#cinii-status")).to_contain_text(doc["checkedAt"][:16].replace("T", " "))
    if doc["status"] != "ok":
        expect(page.locator("#cinii-status.warning")).to_be_visible()
    if not doc["sample"]:
        assert doc["status"] != "ok"
        expect(page.locator("#cinii-board")).to_be_hidden()
        return
    first, second = ([row["id"] for row in group["rows"]] for group in doc["sample"]["groups"])
    either = list(dict.fromkeys(first + second))
    both = [key for key in first if key in second]
    links = page.locator("#cinii-results a")
    for mode, ids in (("all", either), ("0", first), ("1", second), ("both", both)):
        page.select_option("#cinii-set", mode)
        expect(page.locator("#cinii-count")).to_have_text(f'{len(ids)} record' + ('' if len(ids) == 1 else 's'))
        more = page.locator("#cinii-more")
        shown = links.count()
        assert (0 < shown <= len(ids)) if ids else shown == 0
        assert more.is_visible() == (shown < len(ids))
        if mode == "all" and shown < len(ids):
            more.click()
            assert shown < links.count() <= len(ids)
        destinations = links.evaluate_all("items => items.map(item => item.href)")
        assert destinations == [f"https://cir.nii.ac.jp/crid/{key}?lang=en" for key in ids[:len(destinations)]]


def gridpulse(page, expect):
    """Open France, jump to peak solar production and check the reading against all intervals of that Paris day."""
    page.locator('a[href$="france/"]').first.click()
    expect(page.locator("#panel")).to_be_visible()
    # The fallback and the authenticated feed can have different resolutions.
    page.select_option("#first", "SOLAR")
    page.click("#latest")
    page.click("#peak")
    cells = page.locator("tbody tr td:nth-child(2)").all_text_contents()
    values = [float(s.replace(",", "")) for s in cells if s and s != "—"]
    assert len(values) >= 21
    peak = page.locator("#values strong").first.inner_text()
    assert peak.endswith(" MW") and float(peak[:-3].replace(",", "")) == max(values)
    chosen = int(page.input_value("#cursor"))
    expect(page.locator("#when")).to_have_text(page.locator("tbody tr").nth(chosen).locator("td").first.text_content())


def exportneighbours(page, expect):
    """Switch from travel to transport with the UK and select a year in the published services comparison."""
    page.locator('a[href$="mirror/"]').first.click()
    page.select_option("#partner", "GBR")
    page.select_option("#service", "SC")
    years = page.locator("#year option")
    assert years.count() > 1
    page.select_option("#year", index=1)
    year = int(page.input_value("#year"))
    expect(page.locator("#history tr.active th")).to_have_text(str(year))
    sample = page.evaluate("() => fetch('./edition.json',{mode:'same-origin',credentials:'omit'}).then(r=>r.json())")
    values = [r[3:] for r in sample["rows"] if r[:3]==["GBR","SC",year]]
    assert len(values) == 1
    exports, imports = values[0]
    for name, value in [("exports", exports), ("imports", imports), ("gap", imports-exports)]:
        text = page.locator("#"+name).inner_text()
        assert text.endswith(" million USD") and abs(float(text.split()[0].replace(",", ""))-value) <= .005001
    expect(page.locator("#source-note")).to_contain_text("WTO")


def tickercheck(page, expect):
    """Check RY's share class across two markets and compare IBM's depositary receipt with common stock."""
    expect(page.locator("#conclusion")).to_contain_text("Same share class")
    page.click("[data-ticker=IBM]")
    expect(page.locator("#conclusion")).to_contain_text("Different share classes")
    expect(page.locator("#company")).to_contain_text("Canadian DR")
    page.click("[data-ticker=BCE]")
    expect(page.locator("#company")).to_contain_text("BEACON ENERGY")


def gateclock(page, expect):
    """Allow 75 minutes for security on an overnight trip and check Schiphol’s flight number validation."""
    expect(page.locator("#gate")).to_contain_text("09:25")
    page.click("[data-sample=night]")
    expect(page.locator("#gate")).to_contain_text("00:10 +1d")
    page.fill("#queue","75")
    expect(page.locator("#result")).to_contain_text("35 min late")
    page.click('a[href="#schiphol"]')
    expect(page.locator("#amsDay option")).to_have_count(4)
    expect(page.locator("#amsDay option:checked")).to_contain_text("today")
    # A missing flight number is handled locally. Never submit a real lookup.
    page.fill("#amsFlight", "KL")
    page.click("#amsCheck")
    expect(page.locator("#amsStatus")).to_contain_text("two-character airline code and flight number")
    expect(page.locator("#amsResults")).to_be_empty()
    page.select_option("#amsDay", index=2)
    expect(page.locator("#amsStatus")).to_be_empty()
    expect(page.locator("#result")).to_contain_text("35 min late")


def skilloverlap(page, expect):
    """Check the common skills of web developers and system administrators, then filter the matrix."""
    expect(page.locator("#score")).to_contain_text("15 of 35")
    expect(page.locator("#matrix details")).to_have_count(35)
    page.click("#common")
    expect(page.locator("#matrix details")).to_have_count(15)


def achievementatlas(page, expect):
    """Compare two versions of Tetris, then record five earned achievements on Game Boy."""
    expect(page.locator("#totalA")).to_have_text("13")
    expect(page.locator("#totalB")).to_have_text("37")
    expect(page.locator("#delta")).to_contain_text("B has 24 more")
    page.fill("#earnedA","5")
    expect(page.locator("#restA")).to_contain_text("8 left")


def mealreceipt(page, expect):
    """Check five and six rice bowls at October 2026 Canadian prices, then use 150 g of vegetables from the pantry."""
    page.select_option("#meal", "rice")
    page.select_option("#area", "CA")
    page.select_option("#month", "2026-10")
    page.fill("#portions", "5")
    checkout = page.locator("#checkout")
    expect(checkout).to_have_text("$18.50")
    expect(page.locator("#used")).to_have_text("$9.95")
    page.click("#plus")
    expect(checkout).to_have_text("$22.68")
    expect(page.locator("#per")).to_have_text("$1.99")
    vegetables = page.locator("#rows fieldset").filter(has_text="Frozen mixed vegetables")
    stock = vegetables.get_by_label("In pantry (g)")
    stock.fill("149.99")
    expect(checkout).to_have_text("$22.68")
    stock.fill("150")
    expect(checkout).to_have_text("$18.50")
    expect(page.locator("#used")).to_have_text("$11.94")
    expect(page.locator('#references a[href*="product=v1353834324&areas=CA&from=2026-10"]')).to_have_count(1)


def cardchronicle(page, expect):
    """Compare 1993 and 2023 Magic core sets and expansions. Open Arabian Nights and check its two published sizes."""
    expect(page.locator("#year")).to_have_value("1993")
    expect(page.locator("#compare")).to_have_value("2023")
    expect(page.locator("#first .record")).to_have_count(4)
    expect(page.locator("#second .record")).to_have_count(5)
    page.select_option("#type", "expansion")
    expect(page.locator("#first .record")).to_have_count(1)
    page.locator("#set-ARN summary").click()
    expect(page.locator("#set-ARN .body")).to_contain_text("Base size 78 · Total size 92")
    expect(page.locator("#set-ARN time")).to_have_attribute("datetime", "1993-12-17")


def bricktimeline(page, expect):
    """Compare Café Corner with Assembly Square, inspect both years, then check a two-row local building set file."""
    expect(page.locator("#difference")).to_have_text("+1,944 pieces")
    expect(page.locator("#relative")).to_contain_text("+94.5%")
    page.click("#inspect")
    expect(page.locator("#rows")).to_contain_text("Café Corner")
    expect(page.locator("#rows")).to_contain_text("Assembly Square")
    page.click("#open")
    sample = b"set_num,name,year,theme_id,num_parts\n11-1,City,2007,1,24\n12-1,Park,2017,1,48\n"
    page.set_input_files("#files", {"name":"sets.csv", "mimeType":"text/csv", "buffer":sample})
    page.click("#load")
    expect(page.locator("#difference")).to_have_text("+24 pieces")
    expect(page.locator("#rows")).to_contain_text("Park")
    page.click("#restore")
    expect(page.locator("#difference")).to_have_text("+1,944 pieces")


def decadebox(page, expect):
    """Compare Canada Day 1995 at Vancouver and Halifax airports, then solve Tape A and hear the matching date."""
    high = page.locator("#high")
    artist = page.locator("#artist")
    expect(artist).to_contain_text("Bryan Adams")
    expect(high).to_have_text("24.6 °C")
    expect(page.locator("#total")).to_have_text("$5.59")
    page.select_option("#station", "8202250")
    expect(page.locator("#chartlink")).to_have_attribute(
        "href", "https://coolcode.ca/charttimemachine/#date=1995-07-01")
    expect(page.locator("#basketlink")).to_have_attribute(
        "href", "https://coolcode.ca/yesterdaysgroceries/#s=survey&p=1995-07&c=1995-12"
        "&q=v735169.1,v735175.1,v735174.1,v735182.1")
    expect(high).to_have_text("16.0 °C")
    expect(page.locator("#precip")).to_have_text("2.8 mm")
    expect(artist).to_contain_text("Bryan Adams")
    page.click("#next")
    expect(artist).to_contain_text("Rod Stewart")
    expect(page.locator("#song")).to_contain_text("Leave Virginia Alone")
    expect(high).to_have_text("25.3 °C")
    expect(page.locator("#original")).to_have_attribute(
        "href", "https://api.weather.gc.ca/collections/climate-daily/items/8202250.1995.7.8?f=json")
    expect(page.locator("#chartlink")).to_have_attribute(
        "href", "https://coolcode.ca/charttimemachine/#date=1995-07-08")
    expect(page.locator("#total")).to_have_text("$5.59")
    expect(page.locator("#timer")).to_have_text("6 min 40 s")
    page.select_option("#rate", "14400")
    expect(page.locator("#timer")).to_have_text("13 min 20 s")
    expect(page.locator("#bookmark")).to_have_attribute(
        "href", re.compile(r"#date=1995-07-08&station=8202250&kb=1440&bps=14400&"))

    page.locator('a[href$="date-the-tape/"]').first.click()
    for i, remaining in enumerate([6, 2, 2, 1]):
        page.locator(".clue").nth(i).click()
        expect(page.locator("#matrix .yes, #matrix .last")).to_have_count(remaining)
    page.locator("#solution a").click()
    expect(page.locator("#digits")).to_have_value("072395")
    expect(page.locator("#station")).to_have_value("6158350")
    expect(page.locator("#script")).to_contain_text("28.1°C")
    page.click("#call")
    page.wait_for_function('document.getElementById("voice").duration > 5', timeout=15000)
    page.click("#hang")
    expect(page.locator("#voice")).to_be_hidden()


def hardwarebench(page, expect):
    """Compare render speed and jobs per watt-hour, then change the thread count to break the match."""
    summary = page.locator("#summary")
    energy = page.locator("#energy")
    page.click("#example-render")
    expect(summary).to_contain_text("50% more jobs per hour")
    expect(summary).to_contain_text("20% fewer jobs per watt-hour")
    expect(energy).to_be_visible()
    expect(page.locator("#threshold")).to_contain_text("120 W")
    page.fill("#power", "120")
    expect(summary).to_contain_text("same efficiency")
    page.click("#example-threads")
    expect(summary).to_contain_text("Different settings")
    expect(energy).to_be_hidden()
    # A pair of in-memory files has times only. Keep the efficiency chart hidden.
    page.click("#own")
    for side, seconds in (("a", 10), ("b", 8)):
        data = f"workload,settings,seconds\nFrame 42,8 threads,{seconds}\n"
        page.set_input_files("#file-" + side, {
            "name": side + ".csv", "mimeType": "text/csv", "buffer": data.encode()})
        expect(page.locator("#job-" + side)).to_be_enabled()
    page.check("#matched")
    expect(summary).to_contain_text("25% more jobs per hour")
    expect(energy).to_be_hidden()
    expect(page.locator("#missing")).to_be_visible()


def cinematrail(page, expect):
    """Compare two B.C. drive-ins, then find the closing year for Halifax’s Oxford Theatre."""
    left = page.locator("#left")
    right = page.locator("#right")
    expect(left.locator("h3")).to_contain_text("Twilight Drive-In")
    expect(left.locator(".badge")).to_have_text("Former cinema")
    expect(left.locator("ol")).to_contain_text("2024")
    expect(left.locator(".schedule")).to_have_count(0)
    expect(left.locator('a[href*="/screenplaces/"]')).to_have_attribute(
        "href", "https://coolcode.ca/screenplaces/?region=vancouver&record=Q117210102%40Q923243")
    expect(right.locator("h3")).to_contain_text("Starlight Drive-In")
    expect(right.locator('a[href="https://www.starlightdrivein.ca/index.html"]')).to_be_visible()
    page.fill("#search", "Halifax")
    page.get_by_role("button", name="Show Oxford Theatre in slot A").click()
    expect(left.locator("h3")).to_contain_text("Oxford Theatre")
    expect(left.locator("ol")).to_contain_text("2017")
    expect(left.locator(".schedule")).to_have_count(0)
    page.select_option("#b", "valley")
    expect(right.locator("h3")).to_contain_text("Valley Drive-In")
    expect(right).to_contain_text("Cambridge")
    expect(right.locator(".schedule")).to_have_attribute("href", "https://www.valleydrivein.com/")
    expect(page.locator("#bookmark")).to_have_attribute("href", "./?a=oxford&b=valley")


def moneyplayground(page, expect):
    """Find the monthly bill that covers May’s bike repair, then raise it by one cent."""
    short = page.locator("#short")
    finish = page.locator("#finish")
    expect(short).to_have_text("May")
    expect(page.locator("#gap")).to_have_text("$120 short")
    expect(finish).to_have_text("$160")
    original = page.url
    page.click("#solve")
    page.click("#apply")
    expect(page.locator("#cost")).to_have_value("76")
    expect(short).to_have_text("None")
    expect(finish).to_have_text("$448")
    page.click("#month-5")
    expect(page.locator("#equation")).to_contain_text("= $0")
    page.fill("#deposit", "0")
    page.click("#transfer")
    expect(page.locator("#deposit")).to_have_value("24")
    expect(page.locator("#nominal")).to_have_text("$3,534.00")
    expect(page.locator("#purchasing")).to_have_text("$2,899.11")
    page.fill("#cost", "76.01")
    expect(short).to_have_text("May")
    expect(page.locator("#gap")).to_have_text("$0.05 short")
    expect(page).to_have_url(original)


def rainbarrel(page, expect):
    """Replay July 2025 in Fort Langley and Halifax, then raise nightly demand to 25 litres."""
    demand = page.locator("#draw")
    expect(page.locator("#month")).to_have_value("2025-07")
    expect(demand).to_have_value("20")
    for panel, station, first, both, gain in (("A", "1102912", 268, 468, 200), ("B", "8202251", 600, 600, 0)):
        expect(page.locator("#source" + panel)).to_have_attribute(
            "href", re.compile(r"^https://api\.weather\.gc\.ca/.*" + station))
        expect(page.locator("#one" + panel)).to_have_text(f"{first} L")
        expect(page.locator("#two" + panel)).to_have_text(f"{both} L")
        expect(page.locator("#extra" + panel)).to_have_text(f"{gain} L")
    for _ in range(5):
        demand.press("ArrowRight")
    expect(demand).to_have_value("25")
    expect(page.locator("#oneB")).to_have_text("703 L")
    expect(page.locator("#twoB")).to_have_text("750 L")
    expect(page.locator("#extraB")).to_have_text("47 L")
    page.locator("#day").press("End")
    page.click("#prev")
    expect(page.locator("#day")).to_have_value("30")
    expect(page.locator("#readings .B .line .fine")).to_have_text(
        ["3 L used · 0 L spilled", "25 L used · 0 L spilled"])
    # The other tool receives weather selections only. The roof and demand stay local.
    expect(page.locator("#archive")).to_have_attribute(
        "href", "https://coolcode.ca/weatherarchive/?a=1102912&b=8202251"
        "&from=2025-07-01&through=2025-07-31&metric=TOTAL_RAIN#results")


def plaskettplates(page, expect):
    """Follow two March 1922 plates through a velocity reversal, then check hydrogen on the same exposure."""
    selected = page.locator("#selected")
    velocity = page.locator("#velocity")
    phase = page.locator("#paper")
    expect(selected).to_have_value("7282")
    expect(velocity).to_have_text("+200.8")
    expect(phase).to_have_text("0.219")
    page.click("#next")
    expect(selected).to_have_value("7301")
    expect(velocity).to_have_text("−182.6")
    expect(page.locator("#trial")).to_have_text("0.713")
    page.fill("#period", "14.4")
    expect(page.locator("#trial")).to_have_text("0.769")
    expect(phase).to_have_text("0.771")
    page.click('[data-view="published"]')
    page.select_option("#line", "h")
    expect(velocity).to_have_text("−221.8")
    expect(phase).to_have_text("0.771")
    settings = parse_qs(urlsplit(page.locator("#permalink").get_attribute("href")).query)
    assert settings["plate"] == ["7301"] and settings["line"] == ["h"] and settings["view"] == ["published"]


def drifttracks(page, expect):
    """Check a one-day prediction, then follow buoy 0358188 closer to its file origin."""
    expect(page.locator("#plot")).to_be_visible(timeout=25000)
    page.locator("#plot").press("ArrowRight")
    page.locator("#check").click()
    expect(page.locator("#travel")).to_have_text("35.4 km")
    expect(page.locator("#apart")).to_have_text("1.2 km")
    page.locator("#archive-link").click()
    expect(page.locator("#map .trail")).to_be_visible()
    along = page.locator("#along")
    away = page.locator("#away")
    expect(page.locator("#buoy")).to_have_value("0358188")
    expect(along).to_have_text("3,792 km")
    expect(away).to_have_text("2,189 km")
    page.click("#prompt button")
    expect(page.locator("#stamp")).to_contain_text("8 Feb 1990")
    expect(along).to_have_text("1,799 km")
    expect(away).to_have_text("1,271 km")
    page.click("#nextDay")
    expect(along).to_have_text("1,837 km")
    expect(away).to_have_text("1,239 km")
    expect(page.locator("#point")).to_have_attribute("href", "/drifttracks/?buoy=0358188&at=1990-02-09T18")
    expect(page.locator("#coords")).to_contain_text("42.092° W")


def arcadechronicle(page, expect):
    """Identify vertical trackball machines, then try a horizontal screen for two simultaneous players."""
    matches = page.locator("#pair h3:visible")
    expect(page.locator("#control")).to_have_value("trackball")
    expect(page.locator("#screen")).to_have_value("vertical")
    expect(matches).to_have_text(["Centipede", "Millipede"])
    page.select_option("#screen", "horizontal")
    page.select_option("#players", "2")
    expect(matches).to_have_text(["Atari Football", "Marble Madness"])
    page.fill("#query", "side by side")
    expect(matches).to_have_text(["Marble Madness"])
    expect(page.locator('#left a[href*="/Marble_Madness_TM-276_"]')).to_be_visible()
    expect(page.locator("#bookmark")).to_have_attribute("href", "#control=trackball&screen=horizontal&players=2&a=marble")
    page.click("#reset")
    expect(page.locator("#roster")).to_contain_text("Centipede")


def roadplanhistory(page, expect):
    """Follow Highway 103 at Argyle to the plan’s status table, find Aerotech and return by county."""
    title = page.locator("#project-title")
    history = page.locator("#status-history")
    expect(title).to_contain_text("Argyle")
    # The 2025–26 status and a later listing can both be true for the same project.
    report = history.locator("div").filter(has=page.locator(
        'a[href="https://novascotia.ca/tran/highways/5yearplan/highway-plan-2026-27.pdf#page=33"]'))
    expect(report.locator("strong")).to_have_text("Moved Out")
    expect(report.locator("span")).to_have_text("2025–26")
    expect(page.locator('#calendar a[href$="highway-plan-2026-27.pdf#page=24"]')).to_be_visible()
    page.select_option("#earlier", "2025")
    page.select_option("#later", "2026")
    shared = page.locator("#difference div").filter(has_text="In both plans")
    expect(shared.locator("a")).to_have_text(["2028–29"])
    page.fill("#search", "Aerotech")
    matches = page.locator("#matches button")
    matches.filter(has_text="Aerotech").first.click()
    expect(title).to_contain_text("Aerotech")
    expect(report.locator("strong")).to_have_text("Completed")
    expect(history).to_contain_text("Section Completed")
    expect(page.locator("#permalink")).to_have_attribute("href", re.compile(r"#project=aerotech$"))
    page.fill("#search", "")
    page.select_option("#county", "Yarmouth")
    matches.filter(has_text="Argyle Interchange").first.click()
    expect(title).to_contain_text("Argyle")
    expect(report.locator("strong")).to_have_text("Moved Out")
    expect(page.locator('#related a[href="https://coolcode.ca/highwayframe/#area=ns&q=103"]')).to_be_visible()


def applianceplate(page, expect):
    """Carry two refrigerator ratings to Repair Receipt, leave costs behind and reopen both model labels."""
    handoff = "/repairreceipt/#a=2359704&b=4005825&oldKwh=439&newKwh=298"
    link = page.locator("#repair-pair")
    expect(link).to_have_attribute("href", handoff)
    # Change two local assumptions. Only public model numbers and ratings may travel.
    page.fill("#extra", "300")
    page.fill("#rate", "20")
    page.click("#repair-jump")
    expect(page.locator("#repair-rating")).to_contain_text("141 kWh less")
    expect(page.locator("#repair-rating")).to_contain_text("$28.20 saved")
    expect(link).to_have_attribute("href", handoff)
    expect(link).to_have_attribute("referrerpolicy", "no-referrer")
    link.click()
    expect(page.locator("#handoff")).to_be_visible()
    expect(page.locator("#oldKwh")).to_have_value("439")
    expect(page.locator("#newKwh")).to_have_value("298")
    # The calculator's own example uses 15 cents per kWh over four years.
    expect(page.locator("#limit")).to_have_text("$395.40")
    back = page.locator("#back-models")
    expect(back).to_have_attribute("href", "https://coolcode.ca/applianceplate/#a=2359704&b=4005825&similar=0")
    back.click()
    expect(page.locator("#a")).to_have_value("2359704")
    expect(page.locator("#b")).to_have_value("4005825")
    expect(link).to_have_attribute("href", handoff)


def repairreceipt(page, expect):
    """Find the fridge break-even price, add a fifth year and preview an iFixit dishwasher query without changing the receipt."""
    expect(page.locator("#appliance")).to_have_value("fridge")
    limit = page.locator("#limit")
    verdict = page.locator("#verdict")
    expect(limit).to_have_text("$360.00")
    expect(verdict).to_contain_text("Repair saves $120.00")
    page.fill("#quote", "360")
    for selector in ("#repair-total", "#replace-total"):
        expect(page.locator(selector)).to_have_text("$720.00")
    expect(verdict).to_contain_text("Even to the cent")
    page.fill("#quote", "400")
    expect(verdict).to_contain_text("Replace saves $40.00")
    page.fill("#years", "5")
    expect(limit).to_have_text("$450.00")
    expect(verdict).to_contain_text("Repair saves $50.00")
    page.click("#find-guide")
    expect(page.locator("#guides")).to_be_focused()
    doc = page.evaluate("""() => fetch('./guide-check.json',
        {mode:'same-origin', credentials:'omit', cache:'force-cache'}).then(r=>r.json())""")
    expect(page.locator("#guide-status")).to_contain_text(doc["checkedAt"][:16].replace("T", " ") + " UTC")
    if doc["status"] != "ok":
        expect(page.locator("#guide-status.alert")).to_be_visible()
    page.select_option("#guide-category", "dishwasher")
    page.fill("#guide-model", "TEST-42")
    page.fill("#guide-issue", "leaks")
    expect(page.locator("#guide-preview")).to_have_text("Dishwasher TEST-42 leaks")
    expect(page.locator("#guide-search")).to_be_enabled()
    expect(page.locator("#guide-browse")).to_have_attribute("href", "https://www.ifixit.com/Device/Dishwasher")
    expect(page.locator("#appliance")).to_have_value("fridge")
    expect(verdict).to_contain_text("Repair saves $50.00")
    assert "TEST-42" not in page.url


def consolechronicle(page, expect):
    """Compare GameCube video outputs, find DOL-101 by model number and switch to a compatible display."""
    model = page.locator("#model")
    route = page.locator("#route")
    verdict = page.locator("#verdict")
    expect(model).to_have_value("gc-us-001")
    expect(page.locator("#display")).to_have_value("component")
    expect(verdict).to_have_text("Direct cable")
    expect(route).to_contain_text("Digital AV Out")
    expect(route).to_contain_text(re.compile("stereo", re.I))
    page.fill("#search", "DOL-101")
    model.select_option("gc-us-101")
    expect(verdict).to_have_text("No direct cable")
    expect(route).to_contain_text(re.compile("composite", re.I))
    page.select_option("#display", "composite")
    expect(verdict).to_have_text("Direct cable")
    expect(page.locator('#sources a[href*="gcn101_manual_english#page=8"]').first).to_have_attribute(
        "href", re.compile(r"^https://csassets\.nintendo\.com/"))
    link = page.locator("#bookmark")
    settings = parse_qs(urlsplit(link.get_attribute("href")).fragment)
    assert settings["model"] == ["gc-us-101"] and settings["display"] == ["composite"]


def illusionlab(page, expect):
    """Match the apparent heights, inspect the mug shot and fit the custom shot to the frame."""
    ratio = page.locator("#ratio")
    expect(ratio).to_have_text("1×")
    page.fill("#far", "150")
    expect(ratio).to_have_text("0.5×")
    page.click("#match-near")
    expect(page.locator("#near")).to_have_value("1.5")
    expect(ratio).to_have_text("1×")
    page.click("#side")
    expect(page.locator("#diagram")).to_be_visible()
    expect(page.locator("#side-near")).to_have_text("1.5 m")
    expect(page.locator("#side-far")).to_have_text("150 m")
    expect(page.locator("#steps")).to_contain_text("1.386 m")
    page.click('[data-preset="mug"]')
    expect(page.locator("#shot-title")).to_contain_text("Hiker in a mug")
    expect(ratio).to_have_text("1.5×")
    # The custom example has room for a 135 mm lens with a 5% margin on each edge.
    page.click('[data-preset="custom"]')
    page.click("#fit")
    expect(page.locator("#zoom")).to_have_value("135")


def hauntatlas(page, expect):
    """Check the Banff Springs bride story against hotel records and compare it with Montmorency Falls."""
    place = page.locator("#place")
    legend = page.locator("#legend")
    source = page.locator("#story-source")
    record = page.locator("#record-source")
    expect(place).to_contain_text("Lower Fort Garry")
    expect(legend).to_contain_text(re.compile("gravel", re.I))
    expect(source).to_have_attribute("href", re.compile(r"/effrayante-spooky"))
    expect(record).to_have_attribute("href", re.compile(r"/autoguide-selfguided"))
    page.fill("#search", "Banff")
    page.locator("#search").press("Enter")
    expect(place).to_contain_text("Banff Springs")
    expect(legend).to_contain_text(re.compile("bride", re.I))
    expect(page.locator("#record")).to_contain_text("1888")
    expect(source).to_have_attribute("href", re.compile(r"/ghost-stories"))
    expect(record).to_have_attribute("href", re.compile(r"/fairmont-banff-springs/story\.html"))
    expect(page.locator("#answer")).to_be_hidden()
    page.click("#reveal")
    expect(page.locator("#answer")).to_be_visible()
    expect(page.locator("#answer")).to_contain_text("no written confirmation")
    expect(page.locator("#permalink")).to_have_attribute("href", re.compile(r"#banff$"))
    expect(page.locator("#second")).to_have_value("montmorency")
    page.click("#compare")
    comparison = page.locator("#comparison")
    expect(comparison).to_be_visible()
    expect(comparison.locator("strong")).to_have_text(["Banff Springs Hotel · AB", "Montmorency Falls · QC"])
    expect(comparison).to_contain_text("31 July 1759")


def welllayers(page, expect):
    """Check the Alberta 10 km summary, compare two drilling logs at 10 m and reopen them at 5 m."""
    page.click("#ab-tab")
    expect(page.locator("#ab-count")).to_contain_text("AWWID snapshot retrieved")
    summary = page.locator("#ab-summary")
    for value in ("343 GIC records", "10 km", "326 records", "30.48 m"):
        expect(summary).to_contain_text(value)
    expect(page.locator("#ab-depth")).to_have_value("10")
    materials = page.locator("#ab-probe strong")
    expect(materials).to_have_text(["Shale", "Shale"])
    cards = page.locator("#ab-cards article")
    expect(cards).to_have_count(2)
    for i, gic in enumerate(("40000", "257312")):
        expect(cards.nth(i).locator("h3")).to_contain_text("GIC " + gic)
        # Verify each provincial handoff without requesting the full report.
        expect(cards.nth(i).locator('a[href*="ViewReport.aspx"]')).to_have_attribute(
            "href", "https://environment.extranet.gov.ab.ca/apps/GIC/Report/ViewReport.aspx?wellid=" + gic)
    page.click('[data-ab-metres="5"]')
    expect(materials).to_have_text(["Shale", "Till"])
    share = page.locator("#ab-link")
    query = parse_qs(urlsplit(share.get_attribute("href")).query, keep_blank_values=True)
    assert query == {"view": ["ab"], "metres": ["5"], "wells": ["40000,257312"],
                     "reports": ["40000,257312"]}
    share.click()
    expect(page.locator("#ab-depth")).to_have_value("5")
    expect(materials).to_have_text(["Shale", "Till"])
    expect(page.locator("#ab-title")).to_be_in_viewport()


def spectrum(page, expect):
    """Find AM and FM records, compare two 20 m frequencies and play Surrey’s VE7SAR in Morse."""
    page.wait_for_selector("#rows tr")
    for query, value, unit in [("AM radio", "600", "kHz"), ("FM radio", "100", "MHz")]:
        page.fill("#query", query)
        expect(page.locator("#freq")).to_have_value(value)
        expect(page.locator("#unit")).to_have_value(unit)
        expect(page.locator("#tx")).to_have_text(re.compile(r"^[1-9][0-9,]* records?$"))
        expect(page.locator("#atlas-open")).to_have_attribute("href", re.compile("kind=broadcast"))
        if unit == "kHz":
            expect(page.locator("#wavelength")).to_contain_text("499.65 m")
    page.click('[data-mhz="14.2"]')
    expect(page.locator("#wavelength")).to_contain_text("21.11 m")
    expect(page.locator("#use")).to_contain_text("AMATEUR-SATELLITE")
    expect(page.locator("#twenty-edge")).to_have_text("14.250")
    expect(page.locator("#plan-source")).to_have_attribute("href", re.compile(r"^https://www\.rac\.ca/"))
    expect(page.locator("#rule-values")).to_contain_text("6 kHz")
    page.click('[data-mhz="14.300"]')
    expect(page.locator("#freq")).to_have_value(re.compile(r"^14\.30*$"))
    expect(page.locator("#use")).to_contain_text("AMATEUR")
    expect(page.locator("#use")).not_to_contain_text("AMATEUR-SATELLITE")
    page.locator('#follow a[href*="VE7SAR"]').click()
    expect(page.locator("#call")).to_have_text("VE7SAR")
    expect(page.locator("#name")).to_contain_text(re.compile("Surrey Amateur Radio", re.I))
    expect(page.locator("#code button")).to_have_count(6)
    expect(page.locator("#timing")).to_contain_text("5.5 s total")
    expect(page.locator("#beacon")).to_contain_text("50.070 MHz")
    page.click("#listen")
    expect(page.locator("#listen")).to_have_text("Stop")
    page.click("#listen")
    expect(page.locator("#listen")).to_contain_text("VE7SAR")


def auroratrace(page, expect):
    """Look up 23:29 UTC on 10 October 2024 and check the five-minute means on both coasts."""
    expect(page.locator("#lookup")).to_be_enabled()
    page.select_option("#log-date", "2024-10-10")
    page.fill("#log-time", "23:29")
    page.click("#lookup")
    expect(page.locator("#minutes")).to_contain_text("23:25–23:29 UTC")
    expect(page.locator("#vic-value")).to_have_text("+552 nT")
    expect(page.locator("#stj-value")).to_have_text("−622 nT")
    page.click("#hour-view")
    expect(page.locator("#hour-view")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#selection-note")).to_contain_text("1,174 nT")
    page.click("#back")
    expect(page.locator("#minutes")).to_contain_text("23:20–23:24 UTC")
    page.click("#contrast")
    expect(page.locator("#minutes")).to_contain_text("23:25–23:29 UTC")


def satpasses(page, expect):
    """Replay an ISS radio pass over Surrey and compare shared visibility from Halifax and St. John’s."""
    page.locator(".try-radio").click()
    expect(page.locator("#place")).to_have_value("surrey")
    expect(page.locator("#radio-mode")).to_be_checked()
    expect(page.locator("#path-day")).to_contain_text("ISS")
    expect(page.locator("#curve svg")).to_be_visible()
    page.click("#play")
    expect(page.locator("#play")).to_contain_text("Pause")
    for button, sign in [("#jump-start", "+"), ("#jump-end", "−")]:
        page.click(button)
        shifts = []
        for selector in ("#shift", "#shift-uhf"):
            value = page.locator(selector)
            expect(value).to_contain_text("Doppler " + sign)
            shifts.append(float(value.inner_text().split()[1].replace("−", "-")))
        # Both readouts round to 0.01 kHz. Use the same range rate at each frequency.
        assert abs(shifts[1] - shifts[0] * 437.8 / 145.8) < 0.021

    page.locator('a[href$="same-sky/"]').first.click()
    expect(page.locator("#results")).to_be_visible(timeout=20000)
    expect(page.locator("#a")).to_have_value("halifax")
    expect(page.locator("#b")).to_have_value("st-johns")
    if page.is_visible("#overlap"):
        before = page.locator("#utc").inner_text()
        page.click("#last")
        expect(page.locator("#utc")).not_to_have_text(before)
        expect(page.locator("#calendar")).to_be_enabled()
    else:
        # Some 14-day predictions genuinely have no simultaneous viewing window.
        expect(page.locator("#separate .panel")).to_have_count(2)
        expect(page.locator("#calendar")).to_be_hidden()
    page.select_option("#a", "st-johns")
    page.click("#go")
    expect(page.locator("#message")).to_contain_text("different observing sites")


def breaches(page, expect):
    """Find PowerSchool, compare Toronto and Cape Breton, then check the offline backup and payment steps."""
    page.wait_for_selector("#results .record")
    page.fill("#search", "PowerSchool")
    row = page.locator("#results .record").filter(has=page.locator('a[href$="cases/powerschool/"]'))
    expect(row.locator("summary")).to_contain_text(re.compile("PowerSchool", re.I))
    row.locator("summary").click()
    row.locator('a[href$="cases/powerschool/"]').click()
    page.select_option("#board", "toronto")
    page.select_option("#role", "recent-student")
    expect(page.locator("#summary")).to_contain_text(re.compile("health card", re.I))
    page.select_option("#board", "cape-breton")
    page.select_option("#role", "staff-before")
    expect(page.locator("#summary")).to_contain_text("250")
    expect(page.locator("#schools")).to_have_attribute("href", re.compile(r"/schoolcompass/.*province=NS"))
    page.locator('[data-tab="protect"]').click()
    page.wait_for_url("**/breachledger/protect/")
    expect(page.locator("#backups")).to_contain_text(re.compile("offline backup", re.I))
    expect(page.locator("#outages")).to_contain_text(re.compile("cash", re.I))
    expect(page.locator("#remember")).not_to_be_checked()
    task = page.locator('#step-cash')
    task.check()
    expect(page.locator("#outages .counter")).to_contain_text("1 of ")
    task.uncheck()
    expect(page.locator("#outages .counter")).to_contain_text("0 of ")


def prices(page, expect):
    """Find milk, then compare eggs in ON and BC and keep the basket through Minutes of Work."""
    page.wait_for_selector("#product option", state="attached")
    for query in ("1L milk", "milk 1 liter", "1000 mL milk"):
        page.fill("#search", query)
        expect(page.locator("#product option")).to_have_count(1)
        expect(page.locator("#product")).to_have_value("v1353834283")
        expect(page.locator("#plot")).to_be_visible()

    page.goto("https://coolcode.ca/priceatlas/?from=2019-06&through=2020-06")
    page.wait_for_selector("#product option", state="attached")
    page.fill("#search", "12 eggs")
    expect(page.locator("#product option")).to_have_count(1)
    expect(page.locator("#product option:checked")).to_contain_text("Eggs, 1 dozen")
    page.click("#areas-clear")
    for code in ("ON", "BC"):
        page.check(f'#areas input[value="{code}"]')
    page.click("#basket-add")
    page.click("#basket-receipt")
    expect(page.locator("#rt-left")).to_have_value("ON")
    expect(page.locator("#rt-right")).to_have_value("BC")
    page.click("#rt-work")
    expect(page.locator("#place")).to_have_value("ON")
    expect(page.locator("#a")).to_have_value("2019-06")
    expect(page.locator("#b")).to_have_value("2020-06")
    expect(page.locator("#lines")).to_contain_text("Eggs")
    page.click("#till-link")
    expect(page.locator("#rt-right")).to_have_value("BC")
    expect(page.locator("#rt-items")).to_contain_text("Eggs")
    expect(page.locator("#rt-display")).to_contain_text(re.compile(r"Jun.*2020", re.I))


def flights(page, expect):
    """Check that AC186 with a space or a hyphen gives the same exact matches."""
    # The landing page is the quiz. Open the departure collection before waiting for a route.
    page.click("#flightsTab")
    expect(page.locator("#decisionsPanel")).to_be_visible()
    page.wait_for_selector(".route")
    page.select_option("#scope", "all")
    page.select_option("#year", "")
    baseline = None
    for query in ("AC186", "AC 186", "ac-186"):
        page.fill("#search", query)
        choices = page.locator("#departure option").all_text_contents()
        if not choices or not all(re.fullmatch(r"AC[ -]?0*186", s.split(" · ")[1], re.I) for s in choices):
            raise AssertionError("Expected only complete AC186 flight numbers")
        if baseline is not None and choices != baseline:
            raise AssertionError("Alternate flight spelling changed the matched list")
        baseline = choices


def recalls(page, expect):
    """Find Ford F-150 recalls and open the exact 2019 Honda Civic archive."""
    link = page.locator("#vehicle-result a")
    page.fill("#query", "Ford F150")
    expect(link).to_contain_text("FORD F-150")
    first = link.get_attribute("href")
    page.fill("#query", "Ford F-150")
    expect(link).to_have_attribute("href", first)
    page.fill("#query", "2019 Honda Civic")
    expect(link).to_contain_text(re.compile(r"2019 HONDA CIVIC · [1-9][0-9,]* archive record"))
    link.click()
    expect(page.locator("#year")).to_have_value("2019")
    expect(page.locator("#exact")).to_be_checked()
    expect(page.locator("#status")).to_contain_text(re.compile(r"[1-9][0-9,]* matching records?"))


def schools(page, expect):
    """Find dated northern schools and check a board-specific PowerSchool link."""
    page.wait_for_selector("#loading", state="hidden", timeout=60000)
    page.wait_for_selector("#results .record")
    for city, province in [("Iqaluit", "NU"), ("Yellowknife", "NT"), ("Whitehorse", "YT")]:
        page.fill("#query", city)
        expect(page.locator("#results[aria-busy=false] .eyebrow").first).to_contain_text(province + " · ")
        expect(page.locator("#results .source-date").first).to_contain_text("202")
        expect(page.locator("#province")).to_have_value("")
    page.goto("https://coolcode.ca/schoolcompass/?province=ON&board=Toronto+DSB")
    expect(page.locator("#board")).to_have_value("Toronto DSB", timeout=60000)
    expect(page.locator("#results[aria-busy=false] .record").first).to_contain_text("Board or operator · Toronto DSB")
    expect(page.locator("#powerschool-link a")).to_have_attribute(
        "href", "https://coolcode.ca/breachledger/cases/powerschool/?board=toronto")


def homes(page, expect):
    """Find the same Edmonton care home by address and postal code."""
    page.wait_for_selector("#loading", state="hidden", timeout=60000)
    page.wait_for_selector("#results .record")
    for query in ("14407 McQueen Road", "T5N 3L3"):
        page.fill("#query", query)
        record = page.locator("#results[aria-busy=false] .record").first
        expect(record).to_contain_text("AB · Edmonton")
        expect(record).to_contain_text("McQueen Road")


def drawer(page, expect):
    """Compare DigitalNZ catalogue categories, find an ice core exhibit and Halifax inflation, then open Toronto two-bedroom rent in Housing Pulse."""
    page.fill("#q", "DigitalNZ")
    card = page.locator('#prints [data-slug="new-zealand-catalogue-decades"]')
    expect(card).to_be_visible()
    expect(card.locator(".byline")).to_contain_text("DigitalNZ")
    card.locator('input[type="range"]').press("Home")
    expect(card.locator(".readout")).to_contain_text("1850s")
    expect(card.get_by_text("Compare saved counts")).to_have_attribute("href", re.compile("period=1850-01"))
    card.get_by_text("Switch to Newspapers").click()
    expect(page.locator("#prints .printCard").first.locator(".readout")).to_contain_text("Newspapers")
    page.goto("https://coolcode.ca/datadrawer/", wait_until="domcontentloaded")
    page.fill("#q", "ice cores")
    exhibit = page.locator("#relatedExhibits a")
    expect(exhibit).to_be_visible()
    expect(exhibit).to_have_attribute("href", re.compile(r".*/deep-climate/$"))

    page.wait_for_selector("#q", timeout=60000)
    page.fill("#q", "Halifax inflation")
    expect(page.locator("#prints [data-slug=halifax-vancouver-inflation]")).to_be_visible()
    # More relevant charts can be added. Unrelated cities should remain filtered out.
    expect(page.locator("#prints [data-slug] h2").filter(has_not_text=re.compile("Halifax", re.I))).to_have_count(0)
    page.fill("#q", "Toronto rent")
    rent = page.locator('#prints a.handoff[href*="/housing-pulse/"][href*="market=Toronto%2C"]').first
    expect(rent).to_be_visible()
    rent.click()
    expect(page.locator("#left")).to_have_value("Toronto, Census metropolitan area (CMA)")
    expect(page.locator("#metric")).to_have_value("Average asking rent")
    expect(page.locator("#kind")).to_have_value("Apartment - 2 bedrooms")
    expect(page.locator("#period")).to_have_value(re.compile(r"^\d{4}-\d{2}$"))


def archive(page, expect):
    """Find dial-up references and verify the linked issue dates and pages."""
    page.fill("#query", "dial-up")
    page.press("#query", "Enter")
    expect(page.locator("#results h4 a").first).to_be_visible()
    urls = page.locator("#results h4 a").evaluate_all("links => links.map(a=>a.getAttribute('href'))")
    for date, number in [("2001-07-26", 2), ("2003-09-23", 5), ("2006-08-15", 7)]:
        if f"issues/the-daily-{date}.pdf#page={number}" not in urls:
            raise AssertionError(f"Missing dial-up citation for {date}, page {number}")


def international_rates(page, expect):
    """Recompute the biggest gap on shared reporting dates and on standing repo settings."""
    page.click('a[href="#international"]')
    expect(page.locator("#world-mode")).to_be_enabled()
    world, canada = page.evaluate("""() => Promise.all(['international.json', 'snapshot.json'].map(
        path => fetch(path, {mode:'same-origin', credentials:'omit', cache:'force-cache'}).then(r=>r.json())))""")
    canadian = dict(zip(canada["dates"], canada["tracks"]["V39079"]["data"]))
    for mode in ("chile", "turkiye"):
        page.select_option("#world-mode", mode)
        points = []
        for day, value in world[mode]["observations"]:
            if mode == "chile":
                other = canadian.get(day)
            else:
                last = world["repo"]["lastSuccessAt"]
                if not last or day > (datetime.fromisoformat(last.replace("Z", "+00:00")) + timedelta(hours=3)).date().isoformat():
                    continue
                other = next((v for d,v in reversed(world["repo"]["observations"]) if d <= day), None)
            if other is not None:
                points.append((day, round(100 * (value - other), 2)))
        if not points:
            expect(page.locator("#world-panel")).to_be_hidden()
            expect(page.locator("#world-status.alert")).to_contain_text("No comparable days")
            continue
        expect(page.locator("#world-day option")).to_have_count(len(points))
        expect(page.locator("#world-bars rect")).to_have_count(len(points))
        widest = max(points, key=lambda x:(abs(x[1]), x[0]))
        for button, (day, gap) in (("widest",widest), ("latest",points[-1])):
            page.click("#world-" + button)
            expect(page.locator("#world-day")).to_have_value(day)
            displayed = page.locator("#world-gap").inner_text().removesuffix(" bp").replace(",", "")
            assert abs(float(displayed) - gap) < 0.0051
            assert parse_qs(urlsplit(page.url).query)["day"] == [day]
            assert parse_qs(urlsplit(page.url).query)["rates"] == [mode]
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def bankrates(page, expect):
    """Check Chilean policy and Turkish funding gaps, then compare Thailand’s policy and bank rates."""
    international_rates(page, expect)
    page.click('a[href="#thailand"]')
    expect(page.locator("#thai-status")).to_contain_text("Checked ", timeout=30000)
    thai, canada = page.evaluate("""() => Promise.all(['thailand.json', 'snapshot.json'].map(
        path => fetch(path, {mode:'same-origin', credentials:'omit', cache:'force-cache'}).then(r=>r.json())))""")
    expect(page.locator("#thai-status")).to_contain_text(thai["checkedAt"][:16].replace("T", " "))
    if thai["status"] != "ok":
        expect(page.locator("#thai-status.alert")).to_be_visible()
    sample = thai["sample"]
    if sample.get("policy"):
        policy = sample["policy"]["data"]
        target = dict(zip(canada["dates"], canada["tracks"]["V39079"]["data"])).get(policy["date"])
        cards = page.locator("#thai-policy")
        expect(cards).to_contain_text("Announced " + policy["date"])
        if target is None:
            expect(cards).to_contain_text("No same-day observation")
        else:
            expect(cards).to_contain_text("Observed " + policy["date"])
            gap = float(cards.locator("strong").last.inner_text().removesuffix(" bp"))
            assert abs(gap - (policy["rate"] - target) * 100) < 0.0051
    dates = {}
    for market in ("loans", "deposits"):
        for day in (sample.get(market) or {}).get("data", []):
            dates.setdefault(day["date"], {}).update({k:v for k,v in day.items() if k != "date"})
    if not dates:
        assert thai["status"] != "ok"
        expect(page.locator("#thai-banks")).to_be_hidden()
        return
    expect(page.locator("#thai-day option")).to_have_count(len(dates))
    # Prefer a day with a zero in the published range, if one is available.
    day = next((d for d in sorted(dates) if any(v[0] <= 0 for v in dates[d].values())), min(dates))
    page.select_option("#thai-day", day)
    toggle = page.locator("#thai-positive")
    expect(toggle).to_be_checked()
    for positive in (True, False):
        if not positive:
            toggle.uncheck()
        for index, key in enumerate(("term", "mlr", "mrr", "mor")):
            line = page.locator("#thai-ranges > div").nth(index)
            span = dates[day].get(key)
            if not span:
                expect(line).to_contain_text("No observation")
                continue
            if positive and span[0] <= 0:
                span = span[3] if len(span) == 4 else None
                if not span:
                    expect(line).to_contain_text("No positive range available")
                    continue
            lo, hi, count = span[:3]
            actual = [float(v.strip("%")) for v in line.locator("b").inner_text().split(" – ")]
            assert actual == ([lo] if lo == hi else [lo, hi])
            expect(line.locator("small")).to_have_text(f"{count} bank" + ("" if count == 1 else "s"))


def fxreceipt(page, expect):
    """Exchange Canadian dollars for baht and back using one published date and both sides of the spread."""
    with page.expect_response(lambda r: urlsplit(r.url).path == "/fxreceipt/baht.json") as rates:
        page.click('a[href="./baht/"]')
    doc = rates.value.json()
    expect(page.locator("#status")).to_contain_text(doc["checkedAt"][:16].replace("T", " "))
    if doc["status"] != "ok":
        expect(page.locator("#status.warn")).to_be_visible()
    if not doc["sample"]:
        expect(page.locator("#calculator")).to_be_hidden()
        return
    points = [r for r in doc["sample"]["observations"] if r["currency"] == "CAD"]
    expect(page.locator("#currency")).to_have_value("CAD")
    expect(page.locator("#selected")).to_have_text(doc["sample"]["through"])
    point = points[0]
    page.select_option("#day", point["date"])
    page.fill("#amount", "1000")
    expect(page.locator("#history tr.active th")).to_have_text(point["date"])
    baht = 1000 * float(point["buy"])
    for selector, amount, unit in (("#baht", baht, "THB"), ("#back", baht / float(point["sell"]), "CAD")):
        value, currency = page.locator(selector).inner_text().split()
        assert currency == unit and abs(float(value.replace(",", "")) - amount) <= 0.00501


def regional_aid(page, expect):
    """Check a saved Caribbean ranking and compare IATI coverage gaps with distinct activities per country."""
    # Open a saved selection as a first visit. Changing the hash in an open
    # session alone can miss an initial fallback to the worldwide figure.
    page.goto("about:blank")
    with page.expect_response(lambda r: urlsplit(r.url).path == "/aidatlas/data/projects.json") as projects:
        page.goto("https://coolcode.ca/aidatlas/#place=1031&year=2025&rank=regions")
    expect(page.locator("#workspace")).to_be_visible()
    expect(page.locator("#place")).to_have_value("1031")
    expect(page.locator("#place option:checked")).to_contain_text("Caribbean")
    expect(page.locator("#summary")).to_have_attribute("title", re.compile(r"\$[1-9][\d,]*\.\d\d"))
    if page.locator("#expand").is_visible():
        page.click("#expand")
    expect(page.locator("#ranks button").filter(has_text="Caribbean, regional")).to_have_count(1)
    with page.expect_response(lambda r: urlsplit(r.url).path == "/aidatlas/data/coverage.json") as coverage:
        page.click("#compare-link")
    doc = coverage.value.json()
    if doc["status"] != "ok":
        expect(page.locator("#checkState")).to_be_visible()
    if not doc["sample"]:
        expect(page.locator("#country-board")).to_be_hidden()
        return
    from collections import Counter
    activities = projects.value.json()
    local = Counter(c for p in activities for c in {k for k, _ in p["areas"] if k.isalpha()})
    local[""] = len(activities)
    remote = dict(doc["sample"]["countries"])
    remote[""] = doc["sample"]["total"]
    expect(page.locator("#country-board")).to_be_visible()
    expect(page.locator("#file-count")).to_have_text(f'{local[""]:,}')
    expect(page.locator("#index-count")).to_have_text(f'{remote[""]:,}')
    page.select_option("#coverage-mode", "gaps")
    gaps = {c for c in local.keys() | remote.keys() if local[c] != remote.get(c, 0)}
    assert set(page.locator("#coverage-place option").evaluate_all("opts => opts.map(o=>o.value)")) == gaps
    if not gaps:
        expect(page.locator("#coverage-gap")).to_have_text("All reported counts agree.")
    else:
        code = max(gaps)
        page.select_option("#coverage-place", code)
        delta = remote.get(code, 0) - local[code]
        expect(page.locator("#coverage-gap")).to_contain_text(f'{abs(delta):,} {"more" if delta > 0 else "fewer"}')


def habitat(page, expect):
    """Check the Digby habitat example, select a point and return to the overview."""
    page.select_option("#coast", "digby")
    result = page.locator("#inspect")
    expect(result).to_contain_text("Digby coast example")
    expect(result).to_contain_text(re.compile(r" · (Not Suitable|Suitable( and Validated)?)\."))
    page.locator("#map").click()
    expect(result).not_to_contain_text("example")
    page.select_option("#coast", "all")
    expect(result).to_contain_text("Select a point")


def channel_guide(page, expect):
    """Switch channels and subjects and check the suggested links before consent."""
    page.select_option("#subject", "science")
    page.get_by_role("button", name="RASC Vancouver").click()
    expect(page.locator("#query")).to_have_value("RASC Vancouver")
    page.get_by_role("button", name="Ocean Networks Canada").click()
    expect(page.locator("#query")).to_have_value("")
    expect(page.locator("#source-input")).to_have_value("@OceanNetworksCanada")
    page.select_option("#subject", "internet")
    expect(page.locator("#source-input")).to_have_value("")
    expect(page.locator("#feed-link")).to_have_attribute("href", re.compile(r"\?subject=internet$"))
    expect(page.locator("#agree")).not_to_be_checked()


def program_search(page, expect):
    """Find the research tax credit with both SR&ED and RS&DE."""
    expect(page.locator("#more")).to_be_visible()
    for query in ("SR&ED", "RS&DE"):
        page.fill("#q", query)
        expect(page.locator("#records article").first).to_contain_text(
            "Scientific Research and Experimental Development")


def port_coverage(page, expect):
    """Distinguish available port schedules from unpublished or unavailable tables."""
    for code in ("HAL", "CHT", "SJN"):
        page.select_option("#port", code)
        page.click("#reset")
        expect(page.locator("#port")).to_have_value(code)
        expect(page.locator("#coverage-source")).to_have_attribute("href", re.compile("^https://"))
        # A pending schedule can legitimately appear in a later release.
        message = page.locator("#coverage-message").inner_text()
        if "No verified schedule rows" in message or "No published call table" in message:
            expect(page.locator("#result-count")).not_to_contain_text("0 ships")
            expect(page.locator("#export")).to_be_disabled()
        else:
            expect(page.locator("#call-list .call-card").first).to_be_visible()


def businessbench(page, expect):
    """Apply the break-even rent across years and check the two BC census locations."""
    # Select a regional profile, try the tightest annual lease and keep private
    # numbers out of the handoff to the comparable employer-count edition.
    page.fill("#industry-find", "5415")
    page.locator('#industry-matches a[href*="/5415/"]').first.click()
    page.wait_for_url("**/businessbench/records/5415/", wait_until="load")
    page.select_option("#region", "59")
    page.click('a[href="#lease"]')
    expect(page.locator("#history-industry")).to_contain_text("British Columbia")
    page.fill("#history-sales", "200000")
    result = page.locator("#history-result")
    expect(result).to_contain_text("set by")
    year = re.search(r"set by (\d{4})", result.inner_text()).group(1)
    panel = page.locator("#history-breakdown")
    if not panel.evaluate("e=>e.open"):
        panel.locator("summary").click()
    page.locator(f"#history-year-{year} button").click()
    expect(result.locator("strong")).to_contain_text(re.compile(r"\b([1-9]\d*) of \1 matched years would cover costs"))
    path = urlsplit(page.locator('#history-cards a[href*="/mainstreetcensus/"]').first.get_attribute("href"))
    keys = dict(item.split("=", 1) for item in path.query.split("&"))
    if (path.netloc != "coolcode.ca" or set(keys) != {"edition", "industry", "a", "b"}
            or keys["industry"] != "5415" or keys["a"] == keys["b"]
            or not all(keys[k].startswith("59") for k in ("a", "b"))):
        raise AssertionError("Expected two BC towns and only public census fields")


def carecompass(page, expect):
    """Find Halifax by city and province, open its schools and check the link back."""
    expect(page.locator("#status")).to_contain_text("Search a community", timeout=60000)
    page.fill("#query", "Halifax, NS")
    expect(page.locator("#status")).to_contain_text(re.compile(r"^[1-9][\d,]* matching facilit.+ in Halifax, NS", re.I))
    first = page.locator("#status").inner_text()
    page.fill("#query", "Halifax Nova Scotia")
    expect(page.locator("#status")).to_have_text(first)
    if "halifax" in page.url.lower():
        raise AssertionError("Typing a community changed the public URL")
    page.locator("#place-options button").click()
    expect(page.locator("#community")).to_have_value("ns-halifax")
    expect(page.locator("#status")).to_have_text(first)
    page.locator("#school-link a").click()
    expect(page.locator("#community")).to_have_value(re.compile("^Halifax$", re.I), timeout=60000)
    expect(page.locator("#province")).to_have_value("NS")
    expect(page.locator("#results .record").first).to_be_visible(timeout=60000)
    back = page.locator("#care-link a")
    expect(back).to_have_attribute("href", re.compile(r"/carecompass/\?province=NS&community=Halifax$", re.I))
    back.click()
    expect(page.locator("#community")).to_have_value("ns-halifax", timeout=60000)
    expect(page.locator("#status")).to_have_text(first)


def importtrail(page, expect):
    """Look up US crude oil by HS code and retain origin and year through Duty Check."""
    # Keep a historical trade year. Exact values can be revised.
    page.goto("https://coolcode.ca/importtrail/?q=HS+2709.00&year=2024&origin=United+States")
    result = page.locator('#matches [data-code="270900"]')
    expect(result).to_contain_text("Import values only")
    result.click()
    expect(page.locator("#selected")).to_contain_text("270900")
    expect(page.locator("#origin")).to_have_value("US")
    expect(page.locator("#to")).to_have_value("2024")
    expect(page.locator("#math")).to_contain_text(re.compile(r"\$[\d,]+ of \$[\d,]+ CAD"))
    expect(page.locator("#duty")).to_have_attribute(
        "href", re.compile(r"^https://coolcode\.ca/dutycheck/\?code=270900&origin=United\+States[^&]*&year=2024&classification=HS2022$"))
    page.locator("#duty").click()
    expect(page.locator("#origin h3")).to_contain_text("2024 imports · HS 270900")
    page.locator("#origin a").click()
    expect(page.locator("#origin")).to_have_value("US")
    expect(page.locator("#to")).to_have_value("2024")


def processinghistory(page, expect):
    """Reopen March study permit volumes and compare the same values in Data Drawer."""
    page.click("#volume-link")
    expect(page.locator("#volume-bars svg").first).to_be_visible()
    page.select_option("#volume-first", "2025")
    page.select_option("#volume-second", "2023")
    page.select_option("#detail-month", "3")
    share = page.locator("#volume-share")
    expect(share).to_have_attribute("href", re.compile(r"#permit-volume\?a=2025&b=2023&month=3$"))
    page.reload()
    expect(page.locator("#detail-month")).to_have_value("3")
    expect(page.locator("#detail-link")).to_have_attribute(
        "href", "/datadrawer/?drawer=castudypermits&id=processed&from=2023-03&to=2025-03#explore")
    amounts = page.locator("#volume-months tr").nth(2).locator("td").all_text_contents()[:2]
    page.click("#detail-link")
    expect(page.locator("#series")).to_have_value("processed")
    expect(page.locator("#a")).to_have_value("2023-03")
    expect(page.locator("#b")).to_have_value("2025-03")
    expect(page.locator("#figures .big")).to_have_count(2)
    for i, amount in enumerate(reversed(amounts)):
        expect(page.locator("#figures .big").nth(i)).to_contain_text(amount.strip() + " persons")


def calendarrepair(page, expect):
    """Open two copies of an all-day appointment, remove one duplicate and verify the repaired calendar keeps its date."""
    event = ("BEGIN:VEVENT\r\nUID:local-review@example.invalid\r\nDTSTAMP:20261201T000000Z\r\n"
             "SUMMARY:Test appointment\r\nDTSTART;VALUE=DATE:20270314\r\nEND:VEVENT\r\n")
    data = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//CoolCode//Test//EN\r\n" + 2 * event + "END:VCALENDAR\r\n"
    page.set_input_files("#file", {"name": "example.ics", "mimeType": "text/calendar", "buffer": data.encode()})
    expect(page.locator("#events .grid")).to_have_count(2)
    page.click("#remove")
    with page.expect_download() as result:
        page.click("#save")
    repaired = result.value.path().read_bytes()
    assert repaired.count(b"BEGIN:VEVENT") == 1 and event.encode() in repaired


def returnledger(page, expect):
    """Check the example refund, export deadlines and inspect all three all-day dates in Calendar Repair."""
    expect(page.locator("#example")).to_be_visible()
    expect(page.locator("#pending")).to_contain_text("74.50")
    with page.expect_download() as result:
        page.click("#ics")
    data = result.value.path().read_bytes()
    dates = re.findall(rb"^DTSTART;VALUE=DATE:([0-9]{8})\r?$", data, re.MULTILINE)
    assert len(set(dates)) == 3 and data.count(b"BEGIN:VEVENT") == 3
    assert b"Trail shoes" in data and b"Alder Sporting Goods" not in data
    page.goto("https://coolcode.ca/clockchanges/calendarrepair/", wait_until="domcontentloaded")
    page.set_input_files("#file", {"name": "deadlines.ics", "mimeType": "text/calendar", "buffer": data})
    cards = page.locator("#events .grid")
    expect(cards).to_have_count(3)
    expect(cards.filter(has_text="All day")).to_have_count(3)
    expect(cards.filter(has_text="Trail shoes")).to_have_count(1)


def clockdrift(page, expect):
    """Import three hourly samples, verify a clock gaining two parts per million and inspect its last reading."""
    rows = ("timestamp,offset_ms,rtt_ms,temperature_c\n"
            "2026-10-20T08:00:00Z,0,10,29\n"
            "2026-10-20T09:00:00Z,7.2,12,31\n"
            "2026-10-20T10:00:00Z,14.4,11,33\n")
    page.set_input_files("#file", {"name": "test.csv", "mimeType": "text/csv", "buffer": rows.encode()})
    expect(page.locator("#count")).to_have_text("3")
    expect(page.locator("#ppm")).to_have_text(re.compile(r"^\+?2(\.0+)?$"))
    page.locator("#reading").press("End")
    expect(page.locator("#device")).to_contain_text("14.4")
    expect(page.locator("#network")).to_contain_text("11")


def stationkit(page, expect):
    """Find Halifax Dockyard by name and verify both board downloads use that weather station without making a live request."""
    expect(page.locator("#download")).to_be_enabled()
    page.fill("#search", "Halifax")
    page.select_option("#station", "8202240")
    expect(page.locator("#station option:checked")).to_contain_text(re.compile("dockyard", re.I))
    for platform, suffix in (("pi", ".py"), ("esp", ".ino")):
        page.select_option("#board", platform)
        with page.expect_download() as result:
            page.click("#download")
        assert result.value.suggested_filename.endswith(suffix)
        code = result.value.path().read_bytes()
        assert b"msc_id-value=8202240" in code and b"@@ID@@" not in code


def roadpulse(page, expect):
    """Compare Highway 3 closure mentions in the four recovered DriveBC editions against the published annual CSV."""
    page.goto("https://coolcode.ca/roadpulse/?view=history&year=2017&road=route%3AHighway+3&kind=closed",
              wait_until="domcontentloaded")
    expect(page.locator("#hh-total")).to_contain_text("98 distinct report IDs", timeout=30000)
    expect(page.locator("#hh-total")).to_contain_text("77 matching dates")
    with page.expect_download() as saved:
        page.click("#hh-export")
    with saved.value.path().open(encoding="utf-8", newline="") as f:
        rows = {r["year"]: r for r in csv.DictReader(f)}
    assert rows["2006"]["provincial_dates"] == "231"
    for year, dates, ids in [("2009","31","36"), ("2010","36","36"), ("2013","45","44"), ("2017","77","98")]:
        record = rows[year]
        assert record["filter"] == "closed" and record["area"] == "Highway 3"
        assert (record["matching_dates"], record["distinct_ids"]) == (dates, ids)
        assert urlsplit(record["source_csv"]).hostname == "catalogue.data.gov.bc.ca"


def sciencearcade(page, expect):
    """Compare Mars and Earth orbits against saved periods, then reveal a Vancouver tide guess."""
    with page.expect_response(lambda r: urlsplit(r.url).path == "/sciencearcade/planet-years/periods.json") as periods, \
            page.expect_response(lambda r: urlsplit(r.url).path == "/sciencearcade/planet-years/check.json") as checked:
        page.click('a[href="./planet-years/"]')
    years = periods.value.json()["periodYears"]
    report = checked.value.json()
    page.select_option("#choice", "Mars")
    page.click('[data-years="12"]')
    laps = 12 * years["Earth"] / years["Mars"]
    expect(page.locator("#laps")).to_have_text(f"{int(laps)} complete orbits")
    expect(page.locator("#part")).to_contain_text(f"{int((laps % 1)*1000)/10:g}% through")
    if report["status"] != "ok":
        expect(page.locator("#status.warning")).to_be_visible()
    if report["matches"]:
        expect(page.locator("#status")).to_contain_text(report["lastSuccessAt"].replace("T"," ").replace("Z"," UTC"))
        expected = "Within" if report["matches"]["Mars"] else "Outside"
        expect(page.locator("#agreement")).to_contain_text(expected + " 0.1%")
    page.goto("https://coolcode.ca/sciencearcade/field-lab/?gauge=07735#tide", wait_until="domcontentloaded")
    expect(page.locator("#tide-game")).to_be_visible()
    expect(page.locator("#tide-station")).to_have_value("07735")
    expect(page.locator("#tide-hours tr")).to_have_count(72)
    missing = page.locator("#tide-hours td").filter(has_text="Hidden")
    expect(missing).to_have_count(24)
    expect(page.locator("#tide-forecast")).to_have_text("4.688 m")
    page.locator("#tide-slider").press("ArrowRight")
    expect(page.locator("#tide-guess")).to_have_text("4.698 m")
    page.click("#tide-reveal")
    expect(page.locator("#tide-result")).to_contain_text("4.831 m")
    expect(missing).to_have_count(0)
    expect(page.locator("#tide-receipt")).to_have_attribute("href", "/tidereceipt/?station=07735")


def streetworkdiary(page, expect):
    """Filter Vancouver potholes to service provided, then Toronto to completed, and verify the two cities’ different CSV fields."""
    for city, request_type, outcome, column, value in (
        ("vancouver", "Pothole Case", "reason:Service provided", "closure_reason", "Service provided"),
        ("toronto", "Road Pothole / Road Damage", "status:Completed", "status", "Completed"),
    ):
        page.click("#" + city)
        expect(page.locator("#type")).to_have_value(request_type, timeout=30000)
        page.select_option("#outcome", outcome)
        page.click("#inspect")
        rows = page.locator("#rows tr")
        expect(rows.first).to_be_visible()
        with page.expect_download() as saved:
            page.click("#csv")
        with saved.value.path().open(encoding="utf-8-sig", newline="") as f:
            exported = list(csv.DictReader(f))
        assert len(exported) == rows.count() > 0
        assert all(r["city"].lower() == city and r[column] == value for r in exported)
        assert ("calendar_days_to_close" in exported[0]) == (city == "vancouver")


def projectimpact(page, expect):
    """Save a public assessment in an empty browser, find the same project after a reload and remove it."""
    item = page.locator(".entry").first
    expect(item).to_be_visible(timeout=30000)
    if not item.evaluate("entry => entry.open"):
        item.locator("summary").click()
    bookmark = item.locator(".bookmark")
    number = bookmark.get_attribute("data-id")
    assert number
    bookmark.click()
    expect(page.locator("#savedCount")).to_have_text("1")
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("#savedCount")).to_have_text("1", timeout=30000)
    shelf = page.locator("#shortlist")
    if not shelf.evaluate("entry => entry.open"):
        shelf.locator("summary").click()
    expect(shelf.locator("#savedRows")).to_contain_text(number)
    shelf.locator("#savedRows button").click()
    expect(page.locator("#savedCount")).to_have_text("0")


def releasereceipt(page, expect):
    """Follow Nova Scotia’s October 2026 CPI from Data Drawer to Release Receipt and back with the original chart window."""
    page.goto("https://coolcode.ca/datadrawer/?drawer=localcpi&id=CA-NS&from=2025-10&to=2026-10#explore",
              wait_until="domcontentloaded")
    receipt = page.locator('#exhibitLinks a[href*="/releasereceipt/"]')
    query = parse_qs(urlsplit(receipt.get_attribute("href")).query)
    assert query["vectorAt"] == ["41691513"] and query["period"] == ["2026-10"]
    assert query["captured"][0].endswith("Z")
    receipt.click()
    expect(page.locator("#drawer-title")).to_contain_text("Nova Scotia", timeout=30000)
    expect(page.locator("#observed-body tr[aria-current]")).to_contain_text("2026-10-01")
    page.click("#drawer-back")
    expect(page.locator("#series")).to_have_value("CA-NS", timeout=30000)
    window = parse_qs(urlsplit(page.url).query)
    assert window["from"] == ["2025-10"] and window["to"] == ["2026-10"]


def glacierledger(page, expect):
    """Compare Peyto and Place, check the missing 2014 value and verify the 2023 readings in the export."""
    page.goto("https://coolcode.ca/glacierledger/?site=57&compare=41&from=2014&to=2023&year=2023&edition=2026-02-10",
              wait_until="domcontentloaded")
    expect(page.locator("#compare")).to_have_value("41")
    expect(page.locator("#snapshot")).to_contain_text(re.compile(r"[-−]3\.721"))
    with page.expect_download() as download:
        page.click("#download")
    data = list(csv.DictReader(download.value.path().read_text(encoding="utf-8-sig").splitlines(keepends=True)))
    records = {(r["glacier_id"], r["year"]): r for r in data}
    assert len(records) == len(data) == 20
    assert records["41", "2014"]["annual_balance_m_we"] == ""
    assert records["57", "2014"]["used_in_summary"] == "no"
    for site, value in (("57", -2.76), ("41", -3.721)):
        row = records[site, "2023"]
        assert row["used_in_summary"] == "yes" and float(row["annual_balance_m_we"]) == value


def benchmarkwalk(page, expect):
    """Find tablet 88H4682 in Langley and check its monument number and the nearby place-name search."""
    page.goto("https://coolcode.ca/benchmarkwalk/?gcm=813733", wait_until="domcontentloaded")
    expect(page.locator("#gcm")).to_contain_text("813733")
    expect(page.locator("#find")).to_be_enabled()
    page.fill("#query", "88H4682")
    page.click("#find")
    expect(page.locator("#mark")).to_have_text("88H4682")
    expect(page.locator("#gcm")).to_contain_text("415133")
    expect(page.locator("#municipality")).to_contain_text(re.compile("langley", re.I))
    link = urlsplit(page.locator("#names").get_attribute("href"))
    assert link.path in ("/bcplacenames/", "/namesforget/bcplacenames/")
    params = parse_qs(link.fragment)
    lat, lon = map(float, params["near"][0].split(","))
    assert abs(lat - 49.185609) < 0.00001 and abs(lon + 122.675335) < 0.00001


def tidedial(page, expect):
    """Check consecutive Vancouver half-turns, the dial angle and the matching station in Tide Receipt."""
    page.goto(urljoin(page.url, "?station=07735&at=2026-12-18T10:00Z"), wait_until="domcontentloaded")
    expect(page.locator("#duration")).to_have_text("4 h 33 min")
    expect(page.locator("#following")).to_have_text("6 h 46 min")
    expect(page.locator("#angle")).to_contain_text("57.4°")
    expect(page.locator("#receipt")).to_have_attribute("href", re.compile(r"/tidereceipt/\?station=07735$"))
    with page.expect_download() as download:
        page.click("#controller")
    program = download.value.path().read_text(encoding="utf-8")
    # Inspect the downloaded schedule without executing user-facing code.
    plan = json.loads(next(line[7:] for line in program.splitlines() if line.startswith("PLAN = ")))
    assert plan["station"] == "07735" and "--drive" in program
    # 2026-12-18 08:33 UTC, then the predicted low at 13:06 and high at 19:52.
    start = plan["start"]
    for i, length in enumerate(plan["minutes"]):
        if start == 1797582780:
            assert plan["minutes"][i:i + 2] == [273, 406]
            break
        start += length * 60
    else:
        raise AssertionError("Vancouver demonstration interval missing from the controller")


def explainthelight(page, expect):
    """Check the Manitoba example across midnight UTC and verify the date passed to Fireball Ledger."""
    page.goto("https://coolcode.ca/nightfinder/explainthelight/?example=manitoba", wait_until="domcontentloaded")
    expect(page.locator("#utc")).to_contain_text("2026-09-11 01:12:00 UTC")
    expect(page.locator("#fireball")).to_contain_text("01:12:11")
    expect(page.locator("#magnetic")).to_contain_text(re.compile(r"Kp\s+1\b"))
    expect(page.locator("#ledger")).to_have_attribute("href", re.compile(r"/fireballledger/\?day=2026-09-11$"))


def analogbench(page, expect):
    """Check an exception for Hi8 playback, then trace a composite signal to an HDMI input."""
    expect(page.locator("#player")).to_have_value("trv280")
    expect(page.locator("#verdict")).to_contain_text("can’t read Hi8")
    page.select_option("#player", "hi8")
    expect(page.locator("#verdict")).to_contain_text("format matches")
    page.click("#connect")
    page.select_option("#output", "composite")
    page.select_option("#target", "hdmi")
    expect(page.locator("#route-title")).to_contain_text("active HDMI converter")


def accountcheck(page, expect):
    """Lose one monthly waiver and compare two hypothetical Canadian bank plans."""
    expect(page.locator("#quick-result")).to_contain_text("$60.00")
    page.click("#miss")
    expect(page.locator("#quick-result")).to_contain_text("$45.00")
    page.click("#plans-tab")
    expect(page.locator("#plan-result")).to_contain_text("$30.00")
    expect(page.locator("#plan-result")).to_contain_text("Plan A")


def ballparkdiary(page, expect):
    """Check the Canadian rivalry, a World Series finish and the 1994 NL East race."""
    expect(page.locator("#attendance")).to_contain_text("50,436")
    expect(page.locator("#away-runs")).to_have_text("2")
    expect(page.locator("#home-runs")).to_have_text("1")
    expect(page.locator("#music")).to_have_attribute("href", re.compile(r"/charttimemachine/#date=1997-07-01$"))
    count = page.locator("#count")
    archive = count.inner_text().split(" of ")[-1]
    page.click("#rivalry")
    expect(count).to_contain_text("of 43 games")
    page.click("#next")
    expect(page.locator("#attendance")).to_contain_text("34,176")
    expect(page.locator("#line thead th")).to_have_count(17)
    expect(page.locator("#box")).to_have_attribute("href", re.compile(r"/1997/B07020TOR1997\.htm$"))
    page.click("#clear")
    expect(count).to_contain_text(archive)
    page.goto("https://coolcode.ca/ballparkdiary/#game=TOR199310230", wait_until="domcontentloaded")
    expect(page.locator("#phase-label")).to_have_text("World Series · Game 6")
    expect(page.locator("#away-runs")).to_have_text("6")
    expect(page.locator("#home-runs")).to_have_text("8")
    page.goto("https://coolcode.ca/ballparkdiary/#standings=MON-1994-0811", wait_until="domcontentloaded")
    record = page.locator("#standings-body tr.focus-club td")
    expect(record.nth(0)).to_have_text("74")
    expect(record.nth(1)).to_have_text("40")


def cameracabinet(page, expect):
    """Match an instax mini 12 to its film and calculate the cost of eight kept prints."""
    page.select_option("#model", "mini-12")
    expect(page.locator("#film")).to_contain_text(re.compile("instax mini", re.I))
    expect(page.locator("#power")).to_contain_text("LR6")
    page.fill("#price", "25")
    page.fill("#miss", "2")
    expect(page.locator("#keeper")).to_contain_text("$3.13")


def cordcutbench(page, expect):
    """Compare six months of sport with a whole year, including first-year costs."""
    expect(page.locator("#saving")).to_contain_text("$180.00")
    expect(page.locator("#year-two")).to_contain_text("$300.00")
    page.click("#stream-1 .all-months")
    expect(page.locator("#saving")).to_contain_text("$60.00")
    expect(page.locator("#year-two")).to_contain_text("$180.00")


def observatoryatlas(page, expect):
    """Find SFU’s online option and verify that the visitor link goes to the operator."""
    expect(page.locator("#site-name")).to_contain_text("Burke-Gaffney Observatory")
    page.fill("#query", "Burnaby")
    page.select_option("#program", "online")
    expect(page.locator("#site-name")).to_contain_text("Trottier Observatory")
    expect(page.locator("#detail")).to_contain_text("last Friday")
    expect(page.locator("#operator")).to_have_attribute("href", re.compile(r"^https://(www\.)?sfu\.ca/"))


def unexplainedfiles(page, expect):
    """Find the Montréal report and compare it with Shag Harbour’s October 1967 case."""
    expect(page.locator("#case-title")).to_contain_text("Shag Harbour")
    expect(page.locator("#case-date")).to_contain_text("4 October 1967")
    page.fill("#search", "Montreal")
    page.locator("#files a").filter(has_text="Montréal").first.click()
    expect(page.locator("#case-title")).to_contain_text("Montréal")
    page.select_option("#compare", "shag-harbour")
    expect(page.locator("#comparison")).to_contain_text("Shag Harbour")


def circuitbench(page, expect):
    """Change an LED supply voltage, then load the divider with a 10 kΩ resistor."""
    answer = page.locator("#answer")
    expect(answer).to_contain_text("330 Ω")
    page.fill("#supply", "3.3")
    expect(answer).to_contain_text("150 Ω")
    page.click("#tab-divider")
    expect(answer).to_contain_text("2.50 V")
    page.fill("#load", "10")
    expect(answer).to_contain_text("1.67 V")
    page.click("#tab-rc")
    expect(answer).to_contain_text("2.30 s")
    expect(page.locator('a[href$="/puzzlepress/#theme=circuits&seed=1997"]').first).to_be_visible()


def midwayatlas(page, expect):
    """Find World Waterpark in Edmonton, verify its operator link and put it on a day plan."""
    page.fill("#query", "Edmonton")
    page.select_option("#type", "water")
    expect(page.locator("#park-name")).to_contain_text("World Waterpark")
    expect(page.locator("#operator")).to_have_attribute(
        "href", re.compile(r"^https://www\.wem\.ca/things-to-do/attractions/world-waterpark/?$"))
    page.click("#add")
    expect(page.locator("#plan-count")).to_contain_text("1")
    page.fill("#other", "1")
    page.fill("#world-waterpark-rate", "41.25")
    page.fill("#world-waterpark-second", "22.50")
    page.fill("#world-waterpark-extras", "10")
    expect(page.locator("#budgets")).to_contain_text("$115.00")
    expect(page.locator('a[href$="/puzzlepress/#theme=midway&seed=1997"]').first).to_be_visible()


def puzzlepress(page, expect):
    """Open the midway word search, reveal one hint and check the logic puzzle answer key."""
    page.goto("https://coolcode.ca/puzzlepress/#theme=midway&seed=1997", wait_until="domcontentloaded")
    expect(page.locator("#theme")).to_have_value("midway")
    expect(page.locator("#list")).to_contain_text("CAROUSEL")
    expect(page.locator("#progress")).to_contain_text("0 of 8")
    page.click("#hint")
    expect(page.locator("#board .hint")).to_have_count(1)
    page.click("#logic")
    expect(page.locator("#matrix button")).to_have_count(16)
    page.click("#solution")
    expect(page.locator("#status")).to_contain_text("Answer key")


def campcalendar(page, expect):
    """Follow the July RV field note, compare 2024 and weekdays, carry August back from the park guide, then find Kejimkujik’s opening date."""
    page.locator('#presets a[href*="booking-july-rv-campsites-in-nova-scotia"]').click()
    article = page.locator(".article-body")
    expect(article).to_contain_text("97 days")
    expect(article).to_contain_text("53 days")
    article.locator('a[href*="/campcalendar/?"][href$="day=weekend"]').first.click()
    expect(page.locator("#result h2")).to_have_text(["Rissers Beach", "Graves Island"])
    expect(page.locator("#month")).to_have_value("7")
    expect(page.locator("#type")).to_have_value("RV")
    expect(page.locator("#day")).to_have_value("weekend")
    # The field note describes one archive. A later season can change the pooled medians.
    coverage = page.locator("#coverage")
    expect(coverage).to_contain_text(re.compile(r"2011–20\d{2}"))
    original = "2011–2024" in coverage.inner_text()
    if original:
        expect(page.locator("#result .large")).to_have_text(["97 days", "53 days"])
    page.click("#jump")
    row = page.locator("#annual-content tbody tr").filter(has=page.get_by_role("rowheader", name="2024"))
    expect(row.locator("td b")).to_have_text(["93 days", "92 days"])
    page.click("#weekday")
    expect(page.locator("#day")).to_have_value("weekday")
    if original:
        expect(page.locator("#result .large")).to_have_text(["76 days", "20 days"])
    page.locator('#result a[href*="rissers-beach/july/"]').click()
    expect(page.locator("#season-gear")).to_have_value("RV")
    expect(page.locator("#season-day")).to_have_value("weekday")
    page.select_option("#season-month", "8")
    page.click("#season-compare")
    for key, value in (("left", "Rissers Beach"), ("right", "Graves Island"),
                       ("type", "RV"), ("day", "weekday"), ("month", "8")):
        expect(page.locator("#" + key)).to_have_value(value)
    if original:
        expect(page.locator("#result .large")).to_have_text(["85 days", "17 days"])
    page.locator('nav.sections a[href$="booking-dates/"]').click()
    page.select_option('#launch-filters select[name="region"]', "Nova Scotia")
    page.fill('#launch-filters input[name="q"]', "Keji")
    results = page.locator("#dates li:visible")
    expect(results.locator("h2")).to_contain_text("Kejimkujik")
    expect(results.locator("h2 a")).to_have_attribute("href", re.compile(r"^https://parks\.canada\.ca/"))
    expect(results.locator("time")).to_have_attribute("datetime", re.compile(r"^20\d\d-\d\d-\d\d$"))
    opening = results.locator("time").get_attribute("datetime").replace("-", "")
    link = results.locator('a[download][href$=".ics"]')
    expect(link).to_be_visible()
    # Read the linked file through the browser's origin and request restrictions.
    note = link.evaluate("a => fetch(a.href, {mode:'same-origin', credentials:'omit'}).then(r => r.text())")
    note = note.replace("\r\n ", "")
    assert f"DTSTART;VALUE=DATE:{opening}" in note.splitlines() and "Kejimkujik" in note


def cardreceipt(page, expect):
    """Compare a first-year credit card bonus with ongoing rewards, then add a $1,000 balance."""
    expect(page.locator("#net-a")).to_have_text("$270.00")
    expect(page.locator("#net-b")).to_have_text("$367.00")
    expect(page.locator("#gap")).to_contain_text("$97.00")
    page.click("#ongoing")
    expect(page.locator("#net-b")).to_have_text("$217.00")
    page.fill("#balance", "1000")
    expect(page.locator("#net-a")).to_have_text("$70.00")
    expect(page.locator("#net-b")).to_have_text("$97.00")


def check_register_disclosure(receipt, checked, edition, picker_warning, profile_warning):
    """A correctly disclosed fallback can pass the visitor task while collection is failing."""
    observed = datetime.fromisoformat(receipt["source_checks"]["cga"])
    attempted = datetime.fromisoformat(receipt["last_attempt"])
    failed = receipt["failed_sources"]
    if not isinstance(failed, list) or any(not isinstance(key, str) for key in failed):
        raise ValueError("Invalid source failure list")
    retained = "cga" in failed
    review = receipt.get('independent_checks', {}).get('cga', {})
    direct = (review.get('kind') == 'direct' and datetime.fromisoformat(review['checked_at']) == observed)
    # An independent register check can verify the retained rows without
    # clearing the last automated failure or either disclosure.
    if not (observed.tzinfo and attempted.tzinfo and date.fromisoformat(edition)
            <= date.fromisoformat(checked) == observed.date()
            and ((observed <= attempted if retained else observed == attempted) or
                 (direct and attempted < observed <= datetime.now(timezone.utc) + timedelta(minutes=5)))
            and retained == picker_warning == profile_warning):
        raise ValueError("Curaçao register dates or refresh warnings disagree")


def gamblingregulatorwatch(page, expect):
    """Follow Curaçao from the operator filter to the register. Match roster dates, all expiry groups, register warnings and individual certificate results to the published evidence."""
    panel = page.locator('[data-source-panel="cga"]')
    expect(page.locator("#operator-workspace")).to_be_visible()
    page.click('[data-source="cga"]')
    expect(panel).to_be_visible()
    rows = int(panel.locator("dt", has_text="Licence entries").locator("+ dd").inner_text().replace(",", ""))
    assert rows > 0
    edition = panel.locator(".source-edition").inner_text().removeprefix("Register dated ")
    receipt = page.evaluate("""async () => {
        const response = await fetch('./data/status.json', {mode:'same-origin', credentials:'omit'});
        if (!response.ok) throw new Error('No register receipt');
        return response.json();
    }""")
    panel.get_by_role("button", name="Find operators here").click()
    picker = page.locator("#authority-counts")
    expect(picker).to_contain_text("Curaçao · Register checked")
    expect(picker).to_be_visible()
    expect(picker).to_contain_text(receipt["source_checks"]["cga"][:10])
    assert sorted((picker.get_attribute("data-retained") or "").split()) == sorted(receipt["failed_sources"])
    picker_warning = "Earlier records retained" in picker.inner_text()
    register = receipt["cga_register"]
    assert register["rows"] == rows and register["edition"] == edition
    assert 0 < register["distinct"] <= rows
    checks = receipt["certificate_checks"]
    assert checks and len({c["licence_id"] for c in checks}) == len(checks)
    failures = sorted(c["licence_id"] for c in checks if c["state"] != "verified")
    assert failures == sorted(receipt["failed_certificate_checks"])
    link = picker.get_by_role("link", name="Individual certificate checks incomplete")
    expect(link).to_have_count(int(bool(failures)))
    if failures:
        expect(link).to_have_attribute("href", "./regulators/cga/#certificates")
    picker.get_by_role("link", name="Scope and official sources").click()
    expect(page.locator("h1")).to_have_text("Curaçao Gaming Authority")
    checked = page.locator("h1 + p").inner_text().split("Snapshot dated ")[-1]
    warning = page.get_by_text("The latest automated register check failed", exact=False)
    check_register_disclosure(receipt, checked, edition, picker_warning, warning.is_visible())
    items = page.locator("#certificates li")
    expect(items).to_have_count(len(checks))
    for check in checks:
        row = items.filter(has_text=check["licence_id"])
        expect(row).to_have_count(1)
        expect(row).to_contain_text(check["attempted"])
        if check["state"] == "verified":
            expect(row).to_contain_text("Certificate showed")
        else:
            expect(row).to_contain_text("Current certificate status unknown")
            if check["last_verified"]:
                expect(row).to_contain_text("Historical observation only")
                expect(row).to_contain_text(check["last_verified"])
    chart = page.locator("#licence-dates")
    expect(chart).to_contain_text("Register dated " + edition)
    expect(chart.locator("details li")).to_have_count(rows)
    expect(chart.get_by_role("link", name="Official register")).to_have_attribute(
        "href", re.compile(r"^https://gamingcontrol\.spin-cdn\.com/media/license_registry/\d+_"
                           + edition.replace("-", "") + r"_ogl_registry\.pdf$"))


def ferryrecord(page, expect):
    """Compare Nova Scotia ferry unit costs per vehicle and passenger, then inspect conflicting Englishtown traffic counts."""
    page.click('a[href="./nova-scotia/"]')
    page.select_option("#crossing", "petit-passage")
    page.select_option("#period", "2019")
    expect(page.locator("#basis")).to_contain_text("$29.48 per vehicle (inferred)")
    page.locator("#history button", has_text="2018–19").click()
    expect(page.locator("#basis")).to_contain_text("$15.86 per passenger (inferred)")
    page.select_option("#period", "2021")
    page.click('#ranking [value="englishtown"]')
    expect(page.locator("#traffic")).to_contain_text("365,962")
    expect(page.locator("#checks")).to_contain_text("328,983")
    expect(page.locator("#traffic-pdf")).to_have_attribute(
        "href", re.compile(r"^https://openinformation\.novascotia\.ca/download/j2cu-gpra/"))


def position_share(recent, denominator):
    """Recalculate the displayed percentage, including zero and near-boundary shares."""
    from decimal import Decimal, ROUND_HALF_UP
    assert 0 <= recent <= denominator
    if not denominator:
        return "—"
    percent = 100 * recent / denominator
    if 0 < percent < 0.05:
        return "<0.1%"
    if 99.95 <= percent < 100:
        return ">99.9%"
    rounded = Decimal(percent).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return str(rounded).removesuffix(".0") + "%"


def warningreplay(page, expect):
    """Step through two polar low archives and distinguish a missed hour from a verified alert count."""
    with (page.expect_response(lambda r: urlsplit(r.url).path == "/warningreplay/data/polar.json") as capture,
          page.expect_response(lambda r: urlsplit(r.url).path == "/warningreplay/data/polar-archive.json") as archive):
        page.click("#polar-open")
    doc = capture.value.json()
    expect(page.locator("#polar")).to_be_visible()
    page.click("#polar-snow")
    expect(page.locator("#polar-troms")).to_be_visible()
    expect(page.locator("#polar-finnmark")).to_be_hidden()
    page.click("#polar-forecast")
    expect(page.locator("#polar-finnmark")).to_be_visible()
    assert parse_qs(urlsplit(page.url).query)["view"] == ["polar"]
    months = archive.value.json()["months"]
    assert {"2022-12", "2025-01"} <= months.keys()
    expect(page.locator("#polar-map")).to_be_visible()
    for month in ("2022-12", "2025-01"):
        rows = months[month]["records"]
        page.select_option("#polar-month", month)
        expect(page.locator("#polar-record")).to_have_text(rows[0]["id"])
        page.click("#polar-forward")
        expect(page.locator("#polar-record")).to_have_text(rows[1]["id"])
        expect(page.locator("#polar-map")).to_have_attribute("aria-label",re.compile(re.escape(rows[1]["area"])))
        assert parse_qs(urlsplit(page.url).query)["record"] == [rows[1]["id"]]
        page.click("#polar-back")
        expect(page.locator("#polar-record")).to_have_text(rows[0]["id"])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if not doc["samples"]:
        assert doc["status"] != "ok" and doc["checked"] is None and doc["count"] is None
        expect(page.locator("#polar-status")).to_contain_text("No verified check")
        expect(page.locator("#polar-ready")).to_be_hidden()
        return
    if doc["status"] != "ok":
        expect(page.locator("#polar-status")).to_contain_text("Showing earlier observations")
    latest = doc["samples"][-1]
    assert latest["at"] == doc["checked"] and len(latest["sent"]) == doc["count"]
    page.click("#polar-latest")
    grid = page.locator("#polar-grid button")
    expect(grid).to_have_count(24)
    expect(page.locator("#polar-times li")).to_have_count(doc["count"])
    assert parse_qs(urlsplit(page.url).query)["at"] == [doc["checked"]]
    day = doc["checked"][:10]
    hours = {int(item["at"][11:13]):len(item["sent"]) for item in doc["samples"] if item["at"][:10] == day}
    expected = ["gap" if h not in hours else "alert" if hours[h] else "empty" for h in range(24)]
    assert grid.evaluate_all("buttons => buttons.map(b => b.dataset.state)") == expected
    if "gap" in expected:
        grid.nth(expected.index("gap")).click()
        expect(page.locator("#polar-count")).to_contain_text("No check")
        page.click("#polar-latest")
    expect(page.locator("#polar-count")).to_contain_text(f'{doc["count"]} alert')
    assert parse_qs(urlsplit(page.url).query)["at"] == [doc["checked"]]


def beachsheet(page, expect):
    """Follow the Montevideo link and reconcile two beaches with the station snapshot."""
    snapshots = []
    def snapshot(response):
        if urlsplit(response.url).path == "/beachsheet/montevideo/data.json":
            snapshots.append(response)
    page.on("response", snapshot)
    with page.expect_response(lambda r: urlsplit(r.url).path == "/beachsheet/montevideo/status.json") as status_response:
        page.locator('a[href="montevideo/"]').first.click()
    status = status_response.value.json()
    expect(page.locator(".sample-context")).to_contain_text("Current conditions unknown")
    if not status.get("checked_at"):
        assert status["ok"] is False
        expect(page.locator("#receipt")).to_contain_text("No verified snapshot")
        return
    expect(page.locator("#beach")).to_be_visible()
    data = snapshots[-1].json()
    assert data["checked_at"] == status["checked_at"]
    stations = data["stations"]
    assert len({s["id"] for s in stations}) == status["count"] == len(stations) > 0
    codes = sorted({s["beach"] for s in stations if s.get("beach")})
    assert codes == sorted(data["beach_codes"]) and len(codes) == status["beaches"] > 0
    if not status["ok"]:
        expect(page.locator("#receipt")).to_contain_text("Showing an earlier snapshot")
    for code in dict.fromkeys([codes[0], codes[-1]]):
        page.select_option("#beach", code)
        assert parse_qs(urlsplit(page.url).query)["beach"] == [code]
        cards = page.locator("#towers article")
        selected = [s for s in stations if s.get("beach") == code]
        expect(cards).to_have_count(len(selected))
        for station in selected:
            card = cards.filter(has_text=re.compile(re.escape(station["id"]) + r"(?!\d)"))
            expect(card.locator("h3")).to_have_text(station["name"])
            expect(card).to_contain_text("Sea flag")
            expect(card).to_contain_text("Sanitary flag")
            if station["health"] is True:
                expect(card).to_contain_text("Warning recorded")
            if station["safety"] is None:
                expect(card).to_contain_text("Conditions unknown")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def transit_signals(page, expect, home):
    page.goto(home + "signals/?city=auckland", wait_until="domcontentloaded")
    cities = ("auckland", "prague", "washington", "sydney", "saopaulo", "montevideo")
    reports = json.loads(page.locator("#signals-data").text_content())
    assert set(cities) <= reports.keys()
    assert any(reports[c]["status"] == "ok" and reports[c]["sample"] for c in cities)
    expect(page.locator("#base")).to_have_value("all")
    for metric in ("total", "timed"):
        if metric == "timed":
            page.select_option("#base", "timed")
            expect(page.locator("#base")).to_have_value("timed")
        for city in cities:
            card = page.locator(f'#cities a[data-city="{city}"]')
            row = reports[city]
            sample = row["sample"]
            share = position_share(sample["recent"], sample[metric]) if sample else "—"
            expect(card.locator(".share")).to_have_text(share)
            if metric == "total":
                if city == "auckland" and sample:
                    expect(page.locator("#stages .base #total")).to_be_visible()
                continue
            if city != "auckland":
                card.click()
            expect(card).to_have_attribute("aria-current", "true")
            assert parse_qs(urlsplit(page.url).query)["city"] == [city]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if not sample:
                assert row["status"] != "ok"
                expect(page.locator("#stages")).to_be_hidden()
                expect(page.locator("#status.warn")).to_contain_text("No verified snapshot")
                continue
            expect(page.locator("#stages")).to_be_visible()
            expect(page.locator("#stages .base #timed")).to_be_visible()
            assert 0 <= sample["recent"] <= sample["timed"] <= sample["located"] <= sample["total"]
            for key in ("total", "located", "timed", "recent"):
                expect(page.locator("#" + key)).to_have_text(f"{sample[key]:,}")
            if sample["timed"]:
                expect(page.locator("#summary")).to_contain_text(
                    f'{sample["recent"]:,} of {sample["timed"]:,} timed position')
                expect(page.locator("#summary")).to_contain_text(share)
            if row["status"] != "ok":
                expect(page.locator("#status.warn")).to_contain_text("last successful snapshot")
            captured = datetime.fromisoformat(sample["checkedAt"].replace("Z", "+00:00"))
            if datetime.now(timezone.utc) - captured > timedelta(hours=4, seconds=5):
                expect(page.locator("#status.warn")).to_contain_text("over four hours old")


def departure_counts(sample):
    """Independently group predictions and timetable-only entries by quarter hour."""
    issued = datetime.fromisoformat(sample["issuedAt"].replace("Z", "+00:00")).timestamp()
    total, predicted = [0] * 4, [0] * 4
    paired = 0
    for row in sample["rows"]:
        live = row["expected"] is not None
        assert row["realtime"] is live
        elapsed = (row["expected"] if live else row["scheduled"]) - issued
        assert 0 <= elapsed <= 3600
        slot = min(3, int(elapsed // 900))
        total[slot] += 1
        predicted[slot] += int(live)
        paired += int(live and row["scheduled"] is not None)
    return total, predicted, paired


def transit_boards(page, expect, home):
    path = "/transitreceipt/data/world/boards.json"
    with page.expect_response(lambda response: urlsplit(response.url).path == path) as capture:
        page.goto(home + "boards/?city=paris", wait_until="domcontentloaded")
    boards = capture.value.json()
    for city, host in (("paris", "prim.iledefrance-mobilites.fr"), ("sweden", "www.trafiklab.se")):
        tab = page.locator(f'#cities a[data-city="{city}"]')
        if city == "sweden":
            tab.click()
        expect(tab).to_have_attribute("aria-current", "page")
        assert parse_qs(urlsplit(page.url).query)["city"] == [city]
        assert urlsplit(page.locator("#provider").get_attribute("href")).hostname == host
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        row = boards[city]
        sample = row["sample"]
        if not sample:
            assert row["status"] != "ok"
            expect(page.locator("#board")).to_be_hidden()
            expect(page.locator("#status.warn")).to_contain_text("No verified sample")
            continue
        if row["status"] != "ok":
            expect(page.locator("#status.warn")).to_contain_text("last successful sample")
        saved = datetime.fromisoformat(sample["checkedAt"].replace("Z", "+00:00"))
        if datetime.now(timezone.utc) - saved > timedelta(hours=4, seconds=5):
            expect(page.locator("#status.warn")).to_contain_text("over four hours old")
        total, predictions, paired = departure_counts(sample)
        count, live = sum(total), sum(predictions)
        expect(page.locator("#coverage")).to_have_text(f"{live} of {count}" if count else "No departures")
        expect(page.locator("#timeline b")).to_have_text(
            [f"{n} of {d}" for n, d in zip(predictions, total)])
        rows = page.locator("#rows li")
        expect(rows).to_have_count(count)
        for kind, expected in (("other", count-live), ("paired", paired), ("realtime", live)):
            page.select_option("#kind", kind)
            expect(rows).to_have_count(expected)
        slot = predictions.index(max(predictions))
        page.locator("#timeline button").nth(slot).click()
        expect(rows).to_have_count(predictions[slot])
        page.click("#clear")
        expect(rows).to_have_count(count)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def transit_swiss(page, expect, home):
    # Exercise the local controls only. The context also blocks all provider requests.
    page.goto(home + "swiss/", wait_until="domcontentloaded")
    expect(page.locator("#check")).to_be_enabled()
    expect(page.locator("#check")).to_have_text("Check Swiss feed")
    expect(page.locator("footer a[href^='https://opentransportdata.swiss/']")).to_have_attribute(
        "href", "https://opentransportdata.swiss/en/cookbook/realtime-prediction-cookbook/gtfs-rt/")
    page.select_option("#zone", "UTC")
    expect(page.locator("#zone")).to_have_value("UTC")
    expect(page.locator("#report")).to_be_hidden()
    expect(page.locator("#status")).to_contain_text("30 seconds")


def transitreceipt(page, expect):
    """Check Halifax bus gaps, a Hamburg station plan and four forecast boards. Verify GPS shares across six networks including Montevideo, filter Paris and Gothenburg departures, and check the Swiss source link."""
    home = page.url
    page.click("#more-tools > summary")
    for target in ("signals", "boards", "swiss"):
        expect(page.locator(f'#world-tabs a[href="./{target}/"]')).to_be_visible()
    page.click('#world-tabs a[href="./gaps/"]')
    expect(page.locator("#timeline strong")).to_have_text(["10 min", "6 min 56 sec"])
    expect(page.locator("#difference")).to_contain_text("3 min 4 sec shorter")
    expect(page.locator("#receipts a")).to_have_count(4)
    page.click("#manifest > summary")
    page.check("#unmatched")
    page.locator("#trips button").first.click()
    expect(page.locator("#timeline")).to_contain_text("No comparison")
    page.goto(home, wait_until="domcontentloaded")
    page.click("#more-tools > summary")
    page.click('#world-tabs a[href="./facilities/"]')
    expect(page.locator("#station option")).to_have_count(12)
    page.select_option("#station", "2514")
    expect(page.locator("#plan")).to_contain_text("Hamburg Hbf")
    expect(page.locator("#plan")).to_have_attribute(
        "href", "https://www.bahnhof.de/downloads/station-plans/2514.pdf")
    expect(page.locator("#report")).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(home, wait_until="domcontentloaded")
    page.click("#more-tools > summary")
    with page.expect_response(lambda response: urlsplit(response.url).path == "/transitreceipt/data/world/sweden.json") as capture:
        page.click('#world-tabs a[href="./sweden/"]')
    expect(page.locator("#report")).to_be_visible()
    sample = capture.value.json()["sample"]
    rows = sample["rows"]
    assert len(rows) == sample["matched"] > 0
    issued = datetime.fromisoformat(sample["issuedAt"].replace('Z', '+00:00')).timestamp()
    assert all(r["forecast"] - r["scheduled"] == r["delay"] and
               issued <= r["forecast"] <= issued + 3600 for r in rows)
    page.select_option("#sort", "change")
    first = min(rows, key=lambda r: (-abs(r["delay"]), r["forecast"]))
    page.select_option("#route", first["route"])
    trips = [r for r in rows if r["route"] == first["route"]]
    bars = page.locator("#histogram button")
    expect(bars).to_have_count(5)
    totals = [0] * 5
    for trip in trips:
        shift = trip["delay"]
        totals[sum((shift > -300, shift > -60, shift >= 60, shift >= 300))] += 1
    expect(bars.locator("strong")).to_have_text([f"{n:,}" for n in totals])
    from zoneinfo import ZoneInfo
    card = page.locator("#trips li").first
    expect(card.locator(".identity strong")).to_have_text(first["stop"])
    expect(card.locator(".time b")).to_have_text([
        datetime.fromtimestamp(first[k], ZoneInfo("Europe/Stockholm")).strftime("%H:%M:%S")
        for k in ("scheduled", "forecast")])
    bucket = totals.index(max(totals))
    bars.nth(bucket).click()
    expect(bars.nth(bucket)).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#shown")).to_contain_text(f"of {totals[bucket]:,} matched trip")
    page.goto(home, wait_until="domcontentloaded")
    page.click("#more-tools > summary")
    for city, zone in (("portland", "America/Los_Angeles"), ("helsinki", "Europe/Helsinki"),
                       ("stockholm", "Europe/Stockholm")):
        path = f"/transitreceipt/data/world/{city}.json"
        with page.expect_response(lambda response: urlsplit(response.url).path == path) as fetch:
            if city == "portland":
                page.click('#world-tabs a[href="./forecasts/"]')
            else:
                page.click(f'#cities [data-city="{city}"]')
        doc = fetch.value.json()
        assert doc["city"] == city
        expect(page.locator(f'#cities [data-city="{city}"]')).to_have_attribute("aria-current", "page")
        expect(page.locator("#checks li")).to_have_count(len(doc["sources"]))
        sample = doc["sample"]
        if doc["issue"] or any(r["status"] != "ok" for r in doc["sources"].values()):
            expect(page.locator("#notice.alert")).to_be_visible()
        if not sample:
            assert doc["issue"] or any(r["status"] != "ok" for r in doc["sources"].values())
            expect(page.locator("#board")).to_be_hidden()
            continue
        trips = sample["rows"]
        assert len(trips) == min(sample["total"], 100) > 0
        expect(page.locator("#rows li")).to_have_count(len(trips))
        if len(trips) < sample["total"]:
            expect(page.locator("#notice")).to_contain_text(f'100 of {sample["total"]}')
        page.select_option("#sort", "gap")
        first = min(trips, key=lambda r: (-abs(r["forecast"] - r["scheduled"]), r["forecast"]))
        page.select_option("#route", first["route"])
        times = [r for r in trips if r["route"] == first["route"]]
        gaps = [r["forecast"] - r["scheduled"] for r in times]
        counts = [sum(d < 0 for d in gaps), gaps.count(0), sum(d > 0 for d in gaps)]
        expect(page.locator("#bins b")).to_have_text(list(map(str, counts)))
        top = page.locator("#rows li").first
        expect(top.locator(".identity strong")).to_have_text(first["stop"])
        expect(top.locator(".time b")).to_have_text([
            datetime.fromtimestamp(first[k], ZoneInfo(zone)).strftime("%H:%M:%S")
            for k in ("scheduled", "forecast")])
        page.locator("#bins button").nth(counts.index(max(counts))).click()
        expect(page.locator("#rows li")).to_have_count(max(counts))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    transit_signals(page, expect, home)
    transit_boards(page, expect, home)
    transit_swiss(page, expect, home)


def fuelwindow(page, expect):
    """Compare two NSW U91 prices and independently calculate the Australian-dollar gap for two fill amounts."""
    from decimal import Decimal, ROUND_HALF_UP
    with page.expect_response(lambda response: urlsplit(response.url).path == "/fuelwindow/data/nsw.json") as capture:
        page.locator('a[href$="nsw/"]').first.click()
    expect(page.locator("#workspace")).to_be_visible()
    edition = capture.value.json()
    prices = {row["code"]: offer for row in edition["stations"]
              for offer in row["prices"] if offer["fuel"] == "U91"}
    assert len(prices) >= 2
    page.select_option("#fuel", "U91")
    page.fill("#q", "2150")
    if page.locator("#station-a option").count() < 2:
        page.click("#all")
    stations = [page.input_value("#station-" + side) for side in ("a", "b")]
    assert len(set(stations)) == 2 and all(code in prices for code in stations)
    for litres in (37, 50):
        page.fill("#litres", str(litres))
        totals = []
        for side, code in zip(("a", "b"), stations):
            offer = prices[code]
            cents = (Decimal(str(offer["cents"])) * litres).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            totals.append(cents)
            expect(page.locator("#updated-" + side)).to_contain_text(offer["updated"])
            expect(page.locator("#fill-" + side)).to_have_text(f"A${cents / 100:,.2f}")
        expect(page.locator("#gap")).to_have_text(f"A${abs(totals[0] - totals[1]) / 100:,.2f}")


def borderpulse(page, expect):
    """Inspect Coutts in the early 2020 hourly archive and reopen Pacific Highway’s October 2025 monthly service standard."""
    page.click("#hours-tab")
    page.locator("#bp-shortcuts a", has_text="Coutts").click()
    expect(page.locator("#bp-by")).to_have_value("2020")
    expect(page.locator('#bp-bm option[value="4"]')).to_have_js_property("disabled", True)
    expect(page.locator("#bp-readout")).to_contain_text("29 usable")
    expect(page.locator("#bp-files a").last).to_have_attribute("href", re.compile(r"2020-03-31-fr\.csv$"))
    page.click("#standards-tab")
    page.select_option("#std-month", "2025-10")
    page.locator("#std-list button", has_text="Pacific Highway").click()
    expect(page.locator("#std-answer")).to_contain_text("97.04%")
    page.reload()
    expect(page.locator("#std-month")).to_have_value("2025-10")
    expect(page.locator("#std-answer")).to_contain_text("97.04%")


def servicepromise(page, expect):
    """Reconcile passport mail volumes, then compare the fiscal year and the reported percentage for shared services incidents."""
    page.select_option("#year", "2024-2025")
    expect(page.locator("#volume")).to_contain_text("490,138 of 758,062")
    expect(page.locator("#result")).to_have_text(f"{490138 / 758062:.2%}")
    page.click('a[href="./incidents/"]')
    page.select_option("#month", "2026-03")
    page.select_option("#period", "cumulative")
    expect(page.locator("#tiles strong").first).to_have_text("57.81%")
    expect(page.locator("#check")).to_contain_text("54.81%")
    expect(page.locator("#check a")).to_have_attribute(
        "href", re.compile(r"^https://www\.canada\.ca/.*2025-26/departmental-results-report-2025-26\.html#fn8-rf$"))


def lightkeeper(page, expect):
    """Find Sambro by H3632, open the light profile and return to its historical comparison with the navigation warning."""
    # On phones the archive link lives inside the collapsed map menu.
    menu = page.locator("details.view-links")
    if menu.count() and not menu.evaluate("entry => entry.open"):
        menu.locator("summary").click()
        expect(menu).to_have_attribute("open", "")
    page.click('a[href="./history/"]')
    expect(page.locator("#workbench")).to_be_visible()
    page.fill("#query", "H3632")
    expect(page.locator("#name")).to_have_text("Sambro")
    page.click("#profile")
    expect(page).to_have_url(re.compile(r"/records/atl-507/$"))
    page.click('a[href="../../history/#ll=507"]')
    expect(page.locator("#lights")).to_have_value("507")
    expect(page.locator("#name")).to_have_text("Sambro")
    expect(page.locator(".warning")).to_contain_text("Never use for navigation")


def postmarkplaces(page, expect):
    """Follow a Langley Prairie history to its archive identifier, then distinguish an undocumented closing date from confirmed operation in 1756."""
    page.fill("#archive-query", "Langley Prairie")
    page.click("#archive-search button")
    count = page.locator("#resultCount")
    expect(count).to_have_text("4 offices")
    page.select_option("#category", "title")
    expect(count).to_have_text("2 offices")
    page.locator('#results a[href*="office=20374"]').click()
    expect(page.locator("#record")).to_contain_text("Murrayville")
    expect(page.locator("#record .of-tools a")).to_have_attribute("href", re.compile(r"IdNumber=20374\b"))
    page.locator("#record .of-return").first.click()
    page.click('[data-mode="time"]')
    page.fill("#chosenYear", "1755")
    page.press("#chosenYear", "Enter")
    expect(count).to_have_text("1 office in 1755")
    page.click("#later")
    expect(count).to_have_text("0 offices in 1756")
    page.check("#uncertain")
    expect(count).to_have_text("1 office in 1756")


def broadbandatlas(page, expect):
    """Look up Halifax, NS from B.C., inspect a Nova Scotia grid cell, then verify that an invalid place disables export."""
    page.select_option("#region", "BC")
    page.fill("#location", "Halifax, NS")
    page.press("#location", "Enter")
    expect(page.locator("#region")).to_have_value("NS")
    expect(page.locator("#status")).to_contain_text("Halifax · NS")
    result = page.locator("#results .grid-button").first
    expect(result).to_have_text(re.compile(r"^NS\d+$"))
    cell = result.inner_text()
    result.click()
    expect(page.locator("#detail")).to_contain_text(cell)
    expect(page.locator("#export")).to_be_enabled()
    page.fill("#location", "zzzzzz no such location")
    page.press("#location", "Enter")
    expect(page.locator("#export")).to_be_disabled()


def eclipseatlas(page, expect):
    """Find Halifax NS by province abbreviation and verify the Sun’s covered area at the April 2024 eclipse peak."""
    expect(page.locator("#examples button").first).to_be_visible()
    page.fill("#find", "Halifax NS")
    page.get_by_role("button", name="Halifax, NS, CA", exact=True).first.click()
    expect(page.locator("#place")).to_contain_text("Halifax, NS, CA")
    expect(page.locator("#type")).to_have_text("2024-04-08 · Partial here")
    # Eclipse Atlas 7fd3006 corrected partial coverage by area. Its model test
    # gives 0.942495 for Halifax, displayed to one decimal percent.
    expect(page.locator("#amount")).to_have_text("94.2% of the Sun covered")
    expect(page.locator("#share")).to_have_attribute("href", re.compile(r"id=6324729&date=2024-04-08&"))


def shortagediary(page, expect):
    """Find DIN 02471469, then distinguish one labelled report number from the full product history and verify its DIN Compare link."""
    expect(page.locator("#work")).to_be_visible()
    page.fill("#q", "DIN 02471469")
    expect(page.locator("#list button")).to_have_count(1)
    expect(page.locator("#list")).to_contain_text("02471469")
    page.fill("#q", "report #202216")
    expect(page.locator("#summary")).to_have_text("1 matching report · 1 product history")
    expect(page.locator("#history")).to_contain_text("1 matching")
    expect(page.locator('#history a[href*="/dincompare/"]')).to_have_attribute(
        "href", "/dincompare/?din=02471469#provincial")


def prefixdiary(page, expect):
    """Compare Halifax exchange matches with names containing Halifax, then restore the exact Nova Scotia results."""
    expect(page.locator("#rows tr").first).to_be_visible()
    page.fill("#query", "Halifax")
    expect(page.locator("#broad")).to_be_visible()
    summary = page.locator("#summary")
    expect(summary).to_have_text(re.compile(r"^[1-9][\d,]* matches"))
    exact = summary.inner_text()
    assert set(page.locator("#rows td:nth-child(2)").all_inner_texts()) == {"Halifax"}
    assert set(page.locator("#rows td:nth-child(3)").all_inner_texts()) == {"NS"}
    page.check("#broad")
    expect(summary).not_to_have_text(exact)
    assert int(summary.inner_text().split()[0].replace(",", "")) > int(exact.split()[0].replace(",", ""))
    page.uncheck("#broad")
    expect(summary).to_have_text(exact)


def rfctrail(page, expect):
    """Paste RFC-9110 and verify the single HTTP Semantics record and its direct RFC Editor link."""
    expect(page.locator("#results button").first).to_be_visible()
    page.fill("#query", "RFC-9110")
    expect(page.locator("#result-count")).to_have_text("1 matching RFC")
    expect(page.locator("#record-title")).to_have_text("HTTP Semantics")
    expect(page.locator("#record-number")).to_have_text("RFC 9110")
    expect(page.locator("#links a").first).to_have_attribute("href", "https://www.rfc-editor.org/rfc/rfc9110.html")


def blinklog(page, expect):
    """Time a simulated hum, exclude a burst, then switch to seven-second chirps."""
    page.locator('.hum-card a[href$="hum/"]').click()
    expect(page.locator("#period")).to_have_text("Every 54 s")
    expect(page.locator("#bursts tr")).to_have_count(5)
    expect(page.locator("#next")).to_have_text("04:36")
    page.locator("#bursts input").nth(2).uncheck()
    expect(page.locator("#period")).to_have_text("Uneven gaps")
    page.get_by_role("button", name="Quick chirps").click()
    expect(page.locator("#period")).to_have_text("Every 7 s")
    expect(page.locator("#next")).to_have_text("00:44")


def weatherarchive(page, expect):
    """Compare saved 1995 blanket patterns for Toronto and Halifax and inspect a December row."""
    page.locator('a[href$="yarn-weather/"]:visible').first.click()
    expect(page.locator("#explain")).to_contain_text("76 rows")
    expect(page.locator("#info")).to_contain_text("September 16")
    page.click("#initial")
    expect(page.locator("#totalsTitle")).to_have_text("Original pattern")
    page.click("#fitted")
    page.locator("#day").press("End")
    expect(page.locator("#info")).to_contain_text("December 31")
    page.click('[data-id="8202250"]')
    expect(page.locator("#explain")).to_contain_text("133 rows")


def telecompulse(page, expect):
    """Price the same ten-minute call by night in 1950 and by day on a residential line in 1994."""
    page.locator('a[href$="long-distance/"]').first.click()
    expect(page.locator("#price")).to_have_text("$6.70")
    page.click('[data-period="night"]')
    expect(page.locator("#price")).to_have_text("$5.50")
    page.select_option("#year", "1994")
    page.click('[data-period="day"]')
    expect(page.locator("#line")).to_have_value("res")
    expect(page.locator("#price")).to_have_text("$2.80")


def marketshadows(page, expect):
    """Find Carnival passing Amazon on March 20, then load the full Tesla and Ford series outside the opening sample."""
    page.locator('a[href$="robintrack/"]').first.click()
    expect(page.locator("#bars")).to_contain_text("153,397")
    page.locator("#milestones button").first.click()
    expect(page.locator("#day")).to_have_text("Mar 20, 2020")
    expect(page.locator("#moment")).to_contain_text("1,994")
    page.locator("#presets button").filter(has_text="Tesla vs. Ford").click()
    expect(page.locator("#bars")).to_contain_text("911,470")
    expect(page.locator("#day")).to_have_text("Aug 13, 2020")


def tariffbench(page, expect):
    """Model a 300 W rise as a single-hour load, then check the ten-year BC Hydro rate freeze and the 1958 third block."""
    page.locator('a[href$="away-watts/"]').first.click()
    expect(page.locator("#headline")).to_contain_text("300 W")
    expect(page.locator("#energy")).to_have_text("9.57 kWh")
    page.locator("#step").fill("350")
    expect(page.locator("#headline")).to_contain_text("No jump")
    page.click("#demo")
    page.click("#carry")
    expect(page.locator('#devices [data-key="watts"]')).to_have_value("300")
    expect(page.locator('#devices [data-key="hours"]')).to_have_value("1")
    page.locator('a[href$="bc-hydro-history/"]').first.click()
    expect(page.locator("#from option")).to_have_count(52)
    page.click('[data-years="1994,2003"]')
    expect(page.locator("#first")).to_have_text("$61.16")
    expect(page.locator("#second")).to_have_text("$61.16")
    page.click('[data-rate="2008-10-01-final"]')
    expect(page.locator("#unit-price")).to_contain_text("7.21¢")
    page.click('[data-rate="1958-07-24"]')
    expect(page.locator("#unit-price")).to_contain_text("0.9¢")


def slowweb(page, expect):
    """Build the Halifax issue, switch from text to HTML and send the exact byte count to the transfer race."""
    page.locator('a[href$="pocket-freenet/"]').first.click()
    expect(page.locator("#bytes")).to_have_text("500 B")
    expect(page.locator("#preview")).to_contain_text("07:30  07:45  08:00  08:15 AT")
    page.select_option("#format", "html")
    expect(page.locator("#balance")).to_contain_text("over")
    size = re.sub(r"[^0-9]", "", page.locator("#bytes").inner_text())
    page.click("#race")
    expect(page.locator("#amount")).to_have_value(size)


def trailglass(page, expect):
    """Open the Fort to Fort booklet, trim 30 m from each end and check the third stop in the eight-panel print layout."""
    page.locator('a[href$="route-fold/"]').first.click()
    expect(page.locator("#distance")).to_have_text("300 m", timeout=30000)
    expect(page.locator('#record a[href*="/canopycensus/langley/"]')).to_be_visible()
    page.click("#stops button:nth-child(3)")
    expect(page.locator("#location")).to_have_text("150 m")
    page.fill("#front", "30")
    page.fill("#back", "30")
    expect(page.locator("#location")).to_have_text("120 m")
    page.click("#flat")
    expect(page.locator("#preview svg > g")).to_have_count(8)
    expect(page.locator("#pdf")).to_be_enabled()


def halifaxnext(page, expect):
    """Open One More Minute from Halifax Next. Check 31 departure choices and move one minute later with a handoff to Meet by Time."""
    page.locator('#minute-link').click()
    expect(page.locator('#minute')).to_have_value('0')
    expect(page.locator('#steps button')).to_have_count(31, timeout=30000)
    page.click('#next')
    expect(page.locator('#minute')).to_have_value('1')
    expect(page.locator('#choices tr')).to_have_count(31)
    expect(page.locator('#meet')).to_have_attribute('href', re.compile(r'^https://coolcode\.ca/meetbytime/#a='))
    page.click('#previous')
    expect(page.locator('#minute')).to_have_value('0')


def photolab(page, expect):
    """Separate a six-stamp sheet, compare Langley Prairie cancellations and remove the ruler to check gauge suppression."""
    page.locator('a[href$="stamp-tray/"]').first.click()
    expect(page.locator("#count")).to_have_text("6 crops", timeout=30000)
    expect(page.locator("#top")).to_contain_text("10")
    expect(page.locator("#lookup")).to_have_attribute("href", re.compile(r"Langley\+Prairie&date=1911-05-15#finder$"))
    page.click("#next")
    expect(page.locator("#date")).to_have_value("1911-05-17")
    expect(page.locator("#top")).to_contain_text("12")
    page.click("#clearScale")
    expect(page.locator("#top")).to_have_text("—")


CASES = {"telecompulse": telecompulse, "marketshadows": marketshadows,
         "tariffbench": tariffbench, "slowweb": slowweb, "halifaxnext": halifaxnext,
         "photolab": photolab, "trailglass": trailglass,
         "blinklog": blinklog, "weatherarchive": weatherarchive,
         "gamblingregulatorwatch": gamblingregulatorwatch, "ferryrecord": ferryrecord,
         "beachsheet": beachsheet,
         "warningreplay": warningreplay,
         "bankrates": bankrates, "fxreceipt": fxreceipt,
         "transitreceipt": transitreceipt, "borderpulse": borderpulse, "fuelwindow": fuelwindow,
         "servicepromise": servicepromise, "lightkeeper": lightkeeper,
         "postmarkplaces": postmarkplaces, "broadbandatlas": broadbandatlas,
         "eclipseatlas": eclipseatlas, "shortagediary": shortagediary,
         "prefixdiary": prefixdiary, "rfctrail": rfctrail,
         "spectrum-explorer": spectrum, "priceatlas": prices, "sameflight": flights,
         "recallradar": recalls, "schoolcompass": schools, "carehomeatlas": homes,
         "datadrawer": drawer, "archive-shelf": archive, "aidatlas": regional_aid,
         "clamground": habitat, "channelqueue": channel_guide, "programshelf": program_search,
         "portwindow": port_coverage, "breachledger": breaches,
         "businessbench": businessbench, "carecompass": carecompass,
         "importtrail": importtrail, "processinghistory": processinghistory,
         "returnledger": returnledger, "calendarrepair": calendarrepair,
         "clockdrift": clockdrift, "stationkit": stationkit,
         "roadpulse": roadpulse, "projectimpact": projectimpact, "releasereceipt": releasereceipt,
         "streetworkdiary": streetworkdiary, "sciencearcade": sciencearcade,
         "glacierledger": glacierledger, "benchmarkwalk": benchmarkwalk,
         "tidedial": tidedial, "explainthelight": explainthelight,
         "analogbench": analogbench, "accountcheck": accountcheck,
         "ballparkdiary": ballparkdiary, "cameracabinet": cameracabinet,
         "cordcutbench": cordcutbench, "observatoryatlas": observatoryatlas,
         "unexplainedfiles": unexplainedfiles, "circuitbench": circuitbench,
         "midwayatlas": midwayatlas, "puzzlepress": puzzlepress, "cardreceipt": cardreceipt,
         "campcalendar": campcalendar, "auroratrace": auroratrace, "satpasses": satpasses,
         "welllayers": welllayers, "roadplanhistory": roadplanhistory,
         "repairreceipt": repairreceipt, "consolechronicle": consolechronicle,
         "illusionlab": illusionlab, "hauntatlas": hauntatlas, "applianceplate": applianceplate,
         "rainbarrel": rainbarrel, "plaskettplates": plaskettplates,
         "drifttracks": drifttracks, "arcadechronicle": arcadechronicle,
         "decadebox": decadebox, "hardwarebench": hardwarebench,
         "cinematrail": cinematrail, "moneyplayground": moneyplayground,
         "mealreceipt": mealreceipt, "cardchronicle": cardchronicle, "bricktimeline": bricktimeline,
         "gateclock": gateclock, "tickercheck": tickercheck, "skilloverlap": skilloverlap,
         "achievementatlas": achievementatlas, "riverpulse": riverpulse, "census-lens": census_lens,
         "chargegaps": chargegaps,
         "inflation-basket": inflation_basket,
         "airpair": airpair, "datasetexplorer": datasetexplorer, "researchledger": researchledger,
         "gridpulse": gridpulse, "exportneighbours": exportneighbours}


def public_file(route):
    request = route.request
    url = urlsplit(request.url)
    if (request.method != "GET" or url.scheme != "https" or url.netloc != "coolcode.ca"
            or url.path.startswith(("/api/", "/metrics/", "/cdn-cgi/"))):
        return route.abort()
    return route.continue_()


def case_routes(root):
    from measurement import feature_routes
    tools = json.loads((root / 'data/tools.json').read_text())
    routes = {t['id']: t['url'] for t in tools if t['access'] == 'browser'}
    routes.update(feature_routes(root, tools))
    return routes


WIDTHS = (360, 1280)
PASSED = {"pass", "retry"}
RESULTS = PASSED | {"load", "task", "layout", "timeout", "unavailable"}


def check_screen(browser, expect, slug, width, *, verbose=False):
    """Do not include page content, browser diagnostics or query strings in saved results."""
    context = browser.new_context(viewport={"width": width, "height": 860},
                                  user_agent=f"CoolCodeCheck/1.0 HeadlessChrome/{browser.version} (task)",
                                  service_workers="block", extra_http_headers={"Sec-GPC": "1"})
    stage = "load"
    try:
        context.add_init_script("Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})")
        context.route("**/*", public_file)
        context.route_web_socket("**/*", lambda socket: socket.close())
        page = context.new_page()
        route = case_routes(Path(__file__).resolve().parents[1])[slug]
        response = page.goto("https://coolcode.ca" + route if route.startswith("/") else route, wait_until="domcontentloaded", timeout=45000)
        if response is None or not response.ok:
            return stage
        stage = "task"
        CASES[slug](page, expect)
        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            return "layout"
        return "pass"
    except Exception as error:
        if verbose:
            print(str(error)[:500], flush=True)
        return "timeout" if type(error).__name__ == "TimeoutError" else stage
    finally:
        context.close()


def save_progress(output, results):
    """Replace this run's checkpoint atomically after each screen. Unrun screens stay unknown."""
    temp = output.with_suffix(output.suffix + ".tmp")
    temp.write_text(json.dumps(results), encoding="utf-8")
    temp.replace(output)


def run_screens(browser, expect, tools, widths, output, budget):
    """Check both sizes within this run's budget. Never reuse older screens."""
    deadline = time.monotonic() + budget if budget is not None else None
    results = {slug: {str(w): "unavailable" for w in widths} for slug in tools}
    if output:
        save_progress(output, results)
    for slug in tools:
        for width in widths:
            if deadline is not None and time.monotonic() >= deadline:
                print("Browser budget reached. Remaining screens are unavailable.", flush=True)
                return results
            status = check_screen(browser, expect, slug, width, verbose=not output)
            if output and status in ("load", "timeout") and (deadline is None or time.monotonic() + 2 < deadline):
                # A brief load failure should be distinguishable from a repeatable problem.
                print("RETRY", slug, width, status, flush=True)
                time.sleep(2)
                status = check_screen(browser, expect, slug, width)
                if status == "pass":
                    status = "retry"
            results[slug][str(width)] = status
            if output:
                save_progress(output, results)
            print(status.upper(), slug, width, flush=True)
            time.sleep(0.5)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=CASES, action="append", help="repeat to select tools")
    parser.add_argument("--width", type=int, choices=WIDTHS, help="defaults to phone, or both with --report")
    parser.add_argument("--report", type=Path, help="write bounded results for the service monitor")
    parser.add_argument("--budget", type=int, help="stop starting new screens after this many seconds")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright, expect
    expect.set_options(timeout=20000 if args.report else 30000)
    widths = (args.width,) if args.width else WIDTHS if args.report else (360,)
    tools = args.tool or list(CASES)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        results = run_screens(browser, expect, tools, widths, args.report, args.budget)
        browser.close()
    if any(v not in PASSED for screens in results.values() for v in screens.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
