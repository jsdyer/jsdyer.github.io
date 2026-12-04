"""Keep the two date explorers useful even when the archive is offline."""
from urllib.parse import parse_qs, urlparse


def check_weather(browser, base):
    for width in (320, 1280):
        page = browser.new_page(viewport={"width": width, "height": 800})
        errors = []
        requests = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def archive(route):
            query = parse_qs(urlparse(route.request.url).query)
            station = query["CLIMATE_IDENTIFIER"][0]
            requests.append(station)
            if query["datetime"] != ["2020-02-01/2020-02-29"]:
                route.abort()
                return
            rows = [{"properties": {"LOCAL_DATE": "2020-02-09 00:00:00",
                                    "CLIMATE_IDENTIFIER": station, "TOTAL_RAIN": 0,
                                    "TOTAL_RAIN_FLAG": "T" if station == "8202251" else None}}]
            route.fulfill(json={"features": rows}, headers={"Access-Control-Allow-Origin": "*"})

        page.route("https://api.weather.gc.ca/**", archive)
        page.goto(base + "/v2/weather/")
        page.locator("#wx-snapshot").click()
        assert page.locator("#wx-record").is_hidden()
        assert not requests
        page.locator("#wx-target").fill("2020-02")
        page.locator("#wx-load").click()
        page.wait_for_function("document.querySelector('#wx-day').max === '29'")
        assert sorted(requests) == ["8202251", "8403505"]
        assert "Trace (T)" in page.locator("#wx-chart").get_attribute("aria-label")
        assert page.locator("#wx-source-0").get_attribute("href").endswith("8202251.2020.2.9?f=json")
        page.locator("#wx-current").click()
        page.locator("#wx-status").filter(has_text="The chart is unchanged").wait_for()
        assert page.locator("#wx-day").input_value() == "9"
        page.locator("#wx-choice").select_option("whitehorse-yellowknife-snow-depth")
        assert page.locator("#wx-current").is_hidden()
        page.locator("#wx-choice").select_option("whitehorse-yellowknife-snow-depth-recent")
        assert page.locator("#wx-current").is_visible()
        assert "2101310" in page.locator("#wx-coverage").inner_text()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(base + "/v2/winterroads/")
        assert "97 days" in page.locator("#wr-compare").inner_text()
        page.locator("#wr-jump").click()
        assert page.locator("#wr-count").inner_text() == "3 of 3"
        page.locator("#wr-season").select_option("1994")
        assert page.locator("#wr-jump").is_hidden()
        assert page.locator("#wr-compare").is_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        page.close()
