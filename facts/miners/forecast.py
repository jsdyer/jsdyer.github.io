"""Reproduce November 2026 forecast comparisons from public scored receipts."""
from urllib.parse import urlencode
from culture_snapshot import card, evidence, run

REVISION = "175951c07712b6608ecd5a732a3c29556da7c362"
BASE = "https://coolcode.ca/forecastreceipt/"


def mine(read):
    def add(key, station, group, measure, first, second, title, wording, question, alternatives):
        rows, source = read(f"web/data/scores/{station}-noaa-gfs.json")
        url = BASE + "?" + urlencode(dict(station=station, provider="noaa-gfs", group=group,
            metric=measure, day="" if group=="lead" else "1", month="2026-11")) + "#accuracy"

        def result(value):
            cells = [r for r in rows if r["month"]=="2026-11" and
                     (r["day"]==value if group=="lead" else r["day"]==1 and r["period"]==value)]
            n = sum(r["matched"] for r in cells)
            total = sum(r["sum_absolute" if measure=="mae" else "sum_error"] for r in cells)
            score = (f"{total/n:.2f}" if measure=="mae" else f"{total/n:+.2f}") + " °C"
            label = f"{(value-1)*24} to {value*24} hours ahead" if group=="lead" else value
            return score, evidence(label, f"{score} · {n} matches", url)

        a, aa = result(first)
        b, bb = result(second)
        method = ("Sum absolute errors and divide by matches." if measure=="mae" else
                  "Sum forecast minus observation and divide by matches. Positive means too warm.")
        method += (" Each group covers 24 hours from capture and includes its upper boundary." if group=="lead" else
                   " Use the first 24 hours from capture. Overnight starts at local midnight and afternoon at noon. Each lasts six hours.")
        method += " The archive began November 19. Each forecast with an unflagged hourly reading counts, including repeated predictions. The groups may cover different hours or dates."
        row = card("forecast-"+key, title, wording.format(a=a,b=b), method, question, b,
                   [v+" °C" for v in alternatives], [aa,bb])
        entry = dict(row, topic="Forecast accuracy", record=url,
            publisher="Environment and Climate Change Canada hourly observations and NOAA GFS via Open-Meteo",
            source="https://api.weather.gc.ca/collections/climate-hourly",
            snapshot="Forecast Receipt · November 2026 local hours · edition checked December 4, 2026",
            input=source)
        entry["evidence"].extend([
            evidence("Model", "NOAA GFS via Open-Meteo · CC BY 4.0", "https://open-meteo.com/en/docs/single-runs-api"),
            evidence("Station temperatures", "ECCC Data Services licence", "https://eccc-msc.github.io/open-data/licence/readme_en/")])
        return entry

    yield add("halifax-lead","halifax","lead","mae",1,5,
              "Looking five days ahead in Halifax",
              "At Halifax Stanfield in the November 2026 sample, GFS temperatures missed by {a} on average within 24 hours and {b} four to five days ahead.",
              "How large was the average absolute GFS temperature error four to five days ahead at Halifax Stanfield in the November 2026 sample?",
              ["0.82","3.90","4.12"])
    yield add("langley-night","langley","period","mae","Afternoon","Overnight",
              "Langley after midnight",
              "At Langley Regional in the November 2026 sample, first-day GFS temperatures missed by {a} on average in the afternoon and {b} overnight.",
              "How far off were overnight temperatures on average in the first 24 hours of saved GFS forecasts at Langley Regional in the November 2026 sample?",
              ["1.15","0.45","3.12"])
    yield add("halifax-bias","halifax","period","bias","Overnight","Afternoon",
              "Warm overnight, cool by afternoon",
              "First-day GFS forecasts at Halifax Stanfield ran warm overnight ({a}) and cool in the afternoon ({b}) on average in the November 2026 sample.",
              "What was the average signed afternoon error (forecast minus reading) within 24 hours at Halifax Stanfield in the November 2026 GFS sample?",
              ["+0.38","+0.47","-1.50"])


if __name__ == "__main__":
    run("forecast", "forecastreceipt", REVISION, mine)
