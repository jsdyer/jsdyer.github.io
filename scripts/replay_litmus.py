"""Opt-in checks against public CoolCode deployments. No data collection or user accounts."""
import argparse
import os
import re
import time
from urllib.parse import urlsplit


def spectrum(page, expect):
    page.wait_for_selector("#rows tr")
    for query, value, unit in [("AM radio", "600", "kHz"), ("FM radio", "100", "MHz")]:
        page.fill("#query", query)
        expect(page.locator("#freq")).to_have_value(value)
        expect(page.locator("#unit")).to_have_value(unit)
        expect(page.locator("#tx")).to_have_text(re.compile(r"^[1-9][0-9,]* records?$"))
        expect(page.locator("#atlas-open")).to_have_attribute("href", re.compile("kind=broadcast"))
        if unit == "kHz":
            expect(page.locator("#wavelength")).to_contain_text("499.65 m")


def prices(page, expect):
    page.wait_for_selector("#product option", state="attached")
    for query in ("1L milk", "milk 1 liter", "1000 mL milk"):
        page.fill("#search", query)
        expect(page.locator("#product option")).to_have_count(1)
        expect(page.locator("#product")).to_have_value("v1353834283")
        expect(page.locator("#plot")).to_be_visible()


def flights(page, expect):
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
    page.wait_for_selector("#loading", state="hidden", timeout=60000)
    page.wait_for_selector("#results .record")
    for city, province in [("Iqaluit", "NU"), ("Yellowknife", "NT"), ("Whitehorse", "YT")]:
        page.fill("#query", city)
        expect(page.locator("#results[aria-busy=false] .eyebrow").first).to_contain_text(province + " · ")
        expect(page.locator("#results .source-date").first).to_contain_text("202")
        expect(page.locator("#province")).to_have_value("")


def homes(page, expect):
    page.wait_for_selector("#loading", state="hidden", timeout=60000)
    page.wait_for_selector("#results .record")
    for query in ("14407 McQueen Road", "T5N 3L3"):
        page.fill("#query", query)
        record = page.locator("#results[aria-busy=false] .record").first
        expect(record).to_contain_text("AB · Edmonton")
        expect(record).to_contain_text("McQueen Road")


def drawer(page, expect):
    page.fill("#q", "ice cores")
    exhibit = page.locator("#relatedExhibits a")
    expect(exhibit).to_be_visible()
    expect(exhibit).to_have_attribute("href", re.compile(r".*/deep-climate/$"))


def archive(page, expect):
    page.fill("#query", "dial-up")
    page.press("#query", "Enter")
    expect(page.locator("#results h4 a").first).to_be_visible()
    urls = page.locator("#results h4 a").evaluate_all("links => links.map(a=>a.getAttribute('href'))")
    for date, number in [("2001-07-26", 2), ("2003-09-23", 5), ("2006-08-15", 7)]:
        if f"issues/the-daily-{date}.pdf#page={number}" not in urls:
            raise AssertionError(f"Missing dial-up citation for {date}, page {number}")


def regional_aid(page, expect):
    # Open a saved selection as a first visit. Changing the hash in an open
    # session alone can miss an initial fallback to the worldwide figure.
    page.goto("about:blank")
    page.goto("https://coolcode.ca/aidatlas/#place=1031&year=2025&rank=regions")
    expect(page.locator("#workspace")).to_be_visible()
    expect(page.locator("#place")).to_have_value("1031")
    expect(page.locator("#place option:checked")).to_contain_text("Caribbean")
    expect(page.locator("#summary")).to_have_attribute("title", re.compile(r"\$[1-9][\d,]*\.\d\d"))
    if page.locator("#expand").is_visible():
        page.click("#expand")
    expect(page.locator("#ranks button").filter(has_text="Caribbean, regional")).to_have_count(1)


def habitat(page, expect):
    page.select_option("#coast", "digby")
    result = page.locator("#inspect")
    expect(result).to_contain_text("Digby coast example")
    expect(result).to_contain_text(re.compile(r" · (Not Suitable|Suitable( and Validated)?)\."))
    page.locator("#map").click()
    expect(result).not_to_contain_text("example")
    page.select_option("#coast", "all")
    expect(result).to_contain_text("Select a point")


def channel_guide(page, expect):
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
    expect(page.locator("#more")).to_be_visible()
    for query in ("SR&ED", "RS&DE"):
        page.fill("#q", query)
        expect(page.locator("#records article").first).to_contain_text(
            "Scientific Research and Experimental Development")


def port_coverage(page, expect):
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


CASES = {"spectrum-explorer": spectrum, "priceatlas": prices, "sameflight": flights,
         "recallradar": recalls, "schoolcompass": schools, "carehomeatlas": homes,
         "datadrawer": drawer, "archive-shelf": archive, "aidatlas": regional_aid,
         "clamground": habitat, "channelqueue": channel_guide, "programshelf": program_search,
         "portwindow": port_coverage}


def public_file(route):
    request = route.request
    url = urlsplit(request.url)
    if (request.method != "GET" or url.scheme != "https" or url.hostname != "coolcode.ca"
            or url.path.startswith(("/api/", "/metrics/", "/cdn-cgi/"))):
        return route.abort()
    return route.continue_()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=CASES, action="append", help="repeat to select tools")
    parser.add_argument("--width", type=int, choices=(360, 1280), default=360)
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright, expect
    expect.set_options(timeout=30000)
    failures = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for slug in args.tool or CASES:
            context = browser.new_context(viewport={"width": args.width, "height": 860},
                                          service_workers="block", extra_http_headers={"Sec-GPC": "1"})
            context.add_init_script("Object.defineProperty(navigator,'globalPrivacyControl',{get:()=>true})")
            context.route("**/*", public_file)
            page = context.new_page()
            try:
                response = page.goto(f"https://coolcode.ca/{slug}/", wait_until="domcontentloaded", timeout=60000)
                if response is None or not response.ok:
                    raise RuntimeError(f"Page response {response and response.status}")
                CASES[slug](page, expect)
                if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                    raise AssertionError("Document overflow after interaction")
                print("PASS", slug, args.width, flush=True)
            except Exception as error:
                failures.append(slug)
                print("REVIEW", slug, args.width, str(error)[:500], flush=True)
            finally:
                context.close()
            time.sleep(1)
        browser.close()
    if failures:
        raise SystemExit("Recheck " + ", ".join(failures))


if __name__ == "__main__":
    main()
