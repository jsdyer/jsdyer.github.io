"""Mine Weather Archive's source snapshots into facts/data/weather.json.

Run python3 facts/miners/weather.py [--checkout /path/to/weatherarchive] [--check].
A checkout is read at REV with git show. Without it the same revision is fetched
from GitHub. No live station data is mixed into the saved historical edition.
"""
import argparse
import hashlib
import json
import random
import subprocess
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from itertools import groupby
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

REV = "7099fd8c99870b8af0c6afb15c4e3cec7b4dee10"
RAW = f"https://raw.githubusercontent.com/jsdyer/weatherarchive/{REV}/data/"
HASHES = {"groundhog.json": "0be8c7870cea4b8d4cce32e2c8f81d6e6716a9aae6809d45a94455f571453510",
          "station-examples.json": "879b0b82ecca30661721e65a4fcf75c0d3774c0277bcfe1d7fff98bf911aeae8"}
BASE = "https://coolcode.ca/weatherarchive/"
PUBLISHER = "Environment and Climate Change Canada"
POLICY = "Unflagged numeric readings and E-flagged estimates count. Trace, missing and other flags are excluded."
WINDOW = "Halifax Stanfield’s 42-day periods starting February 3 each year from 1999 to 2023"
STATIONS = "The airport series uses climate ID 8202250 through 2012 and 8202251 thereafter."
OUT = Path(__file__).resolve().parents[1] / "data/weather.json"


def snapshot(name, checkout):
    if checkout:
        data = subprocess.check_output(["git", "-C", str(checkout), "show", f"{REV}:data/{name}"])
    else:
        with urlopen(RAW + name, timeout=40) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f"Unexpected contents in {name}")
    return json.loads(data, parse_float=Decimal, parse_int=Decimal)


def number(value, flag):
    return value if isinstance(value, Decimal) and flag in (None, "", "E") else None


def fmt(value, unit="", digits=1):
    n = Decimal(value).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return f"{format(n.normalize(), 'f').replace('-', '−')} {unit}".strip()


def day(iso):
    d = date.fromisoformat(iso)
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def days(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]


def mean(values):
    return sum(values) / len(values)


def station_url(station, start, end):
    query = urlencode(dict(f="json", CLIMATE_IDENTIFIER=station, datetime=f"{start}/{end}", limit=500, sortby="LOCAL_DATE"))
    return "https://api.weather.gc.ca/collections/climate-daily/items?" + query


def annual_link(year):
    return f"{BASE}groundhog/{year}/"


def cell(dt, measure):
    return f"{BASE}weather-loom/?date={dt}&metric={measure}"


def evidence(label, value, url):
    return {"label": label, "value": value, "url": url}


def card(slug, title, fact, method, question, options, answer, record, source, rows, edition, file):
    options = list(dict.fromkeys([answer, *options]))[:4]
    if len(options) != 4 or not 2 <= len(rows) <= 6:
        raise ValueError(f"Insufficient choices or evidence for {slug}")
    random.Random(slug).shuffle(options)
    return dict(id="weather-"+slug, topic="Weather", title=title, fact=fact, method=method, question=question,
                options=options, answer=answer, record=record, source=source, publisher=PUBLISHER,
                evidence=rows, snapshot="Weather Archive station observations saved " + edition, input=RAW + file)


def magnitude_choices(value, unit, digits=1, *, allow_negative=False):
    """Offer plausible magnitudes on either side rather than always making the largest choice correct."""
    step = Decimal("0.2") if abs(value) < 2 else Decimal(2 if abs(value) < 12 else 5)
    if unit == "days":
        step = Decimal(2)
    alternatives = [value + k * step for k in (-2, 1, -1, 2, 3, 4)]
    return [fmt(v, unit, digits) for v in alternatives if allow_negative or v >= 0]


def count_choices(target, maximum):
    return [str(n) for delta in (2, -3, -1, 4, -5, -6, 1, 3)
            if 0 <= (n := target + delta) <= maximum]


def pair_facts(data):
    out = []
    labels = {"SNOW_ON_GROUND": ("snow depth", "cm"), "SPEED_MAX_GUST": ("peak gust", "km/h"),
              "TOTAL_RAIN": ("rainfall", "mm"), "TOTAL_SNOW": ("snowfall", "cm")}
    for ex in data["examples"]:
        name = ex["slug"]
        metric, unit = labels[ex["metric"]]
        period = date.fromisoformat(ex["start"]).strftime("%B %Y")
        a, b = ex["stations"]
        city = [s["city"] for s in (a, b)]
        us = [station_url(s["id"], ex["start"], ex["end"]) for s in (a, b)]
        record = f"{BASE}comparisons/{name}/"
        axis = days(ex["start"], ex["end"])
        values = [{dt: number(v, flag) for dt, v, flag in s["days"]} for s in (a, b)]
        if any(len(station["days"]) != len(val) or not set(val) <= set(axis)
               for station, val in zip((a,b), values)):
            raise ValueError("Unexpected source dates")
        matches = [(dt, values[0].get(dt), values[1].get(dt)) for dt in axis
                   if all(val.get(dt) is not None for val in values)]
        n = len(matches)
        coverage = f"{n} of {len(axis)} local dates in {period} have numeric {metric} at both stations."
        method = coverage + " " + POLICY
        scope = f"the {n} matched station dates in {period}"
        def make(key, title, fact, calculation, question, choices, answer, rows, side=0):
            out.append(card(name+"-"+key, title, fact, calculation+" "+method, question, choices, answer,
                            record, us[side], rows, data["retrieved"], "station-examples.json"))

        # Exact decimal sorting avoids manufacturing a unique maximum through binary rounding.
        gaps = sorted(matches, key=lambda row: abs(row[1] - row[2]), reverse=True)
        dt, va, vb = gaps[0]
        gap = abs(va-vb)
        if gap != abs(gaps[1][1]-gaps[1][2]):
            make("gap", f"{city[0]} and {city[1]} were {fmt(gap, unit)} apart",
                 f"On {day(dt)}, the {metric} readings were {fmt(va,unit)} at {city[0]} and {fmt(vb,unit)} at {city[1]}. "
                 f"The {fmt(gap,unit)} gap was the widest on {scope}.",
                 "Subtract the two readings on each shared date and sort by the absolute difference.",
                 f"What was the largest same-day {metric} gap between {city[0]} and {city[1]} on {scope}?",
                 magnitude_choices(gap,unit), fmt(gap,unit),
                 [evidence(city[0]+" · "+day(dt),fmt(va,unit),us[0]),evidence(city[1]+" · "+day(dt),fmt(vb,unit),us[1])],
                 int(vb>va))

        wins = [sum(x>y for _,x,y in matches),sum(y>x for _,x,y in matches)]
        ties = n-sum(wins)
        if wins[0] != wins[1]:
            s = int(wins[1]>wins[0])
            count = wins[s]
            make("days-ahead", f"{city[s]} led in {metric} on {count} of {n} comparable dates",
                 f"{city[s]} had the higher {metric} on {count} of {scope} in its comparison with {city[1-s]}."
                 + (f" {city[1-s]} led on {wins[1-s]} days." if wins[1-s] else "")
                 + (f" The stations tied on {ties} days." if ties else ""),
                 "Count strict daily comparisons after aligning the two station series by local date.",
                 f"On how many of {scope} did {city[s]} have higher {metric} than {city[1-s]}?",
                 count_choices(count,n),str(count),
                 [evidence(city[i]+" higher",f"{wins[i]} days",us[i]) for i in (0,1)]
                 +[evidence("Equal readings",f"{ties} days",record)],s)

        common = [evidence("Matched dates",f"{n} of {len(axis)}",record)]
        if ex["metric"] == "SNOW_ON_GROUND":
            av = [mean([r[i] for r in matches]) for i in (1,2)]
            difference = abs(av[0]-av[1])
            higher = int(av[1]>av[0])
            make("depth-average", f"{city[higher]}’s snowpack averaged {fmt(difference,unit)} deeper",
                 f"Across {scope}, snow depth averaged {fmt(av[0],unit)} at {city[0]} and {fmt(av[1],unit)} at {city[1]}.",
                 "Average each station’s snow depth on the same numeric dates, then subtract the unrounded means.",
                 f"Averaged over {scope}, how much deeper was the snow at {city[higher]} than at {city[1-higher]}?",
                 [fmt(x,unit) for x in (*av, gap)],fmt(difference,unit),
                 [evidence(city[i]+" mean depth",fmt(av[i],unit),us[i]) for i in (0,1)] + common,higher)
        if ex["metric"] == "SPEED_MAX_GUST":
            qualifying = [(dt,x,y) for dt,x,y in matches if max(x,y)>=60]
            count=len(qualifying)
            make("gust-sixty", f"Prairie gusts reached 60 km/h on {count} comparable days",
                 f"Regina or Winnipeg recorded a gust of at least 60 km/h on {count} of {scope}.",
                 "Take the higher of the two daily peak gusts, then count the shared dates reaching 60 km/h.",
                 f"On how many of {scope} did either Regina or Winnipeg report a gust of at least 60 km/h?",
                 count_choices(count,n),str(count),
                 [evidence(day(dt),f"{city[0]} {fmt(x,unit)} · {city[1]} {fmt(y,unit)}",record)
                  for dt,x,y in qualifying[:6]])
        if ex["metric"] in ("TOTAL_RAIN","TOTAL_SNOW"):
            totals = [sum(row[i] for row in matches) for i in (1,2)]
            higher = int(totals[1]>totals[0])
            delta = abs(totals[0]-totals[1])
            make("matched-total", f"{city[higher]} measured {fmt(delta,unit)} more {metric}",
                 f"Over {scope}, {city[0]} accumulated {fmt(totals[0],unit)} of {metric} and {city[1]} accumulated {fmt(totals[1],unit)}.",
                 "Sum daily amounts over the common numeric dates only. Subtract the smaller sum from the larger.",
                 f"How much more {metric} did {city[higher]} receive than {city[1-higher]} over {scope}?",
                 [fmt(x,unit) for x in (*totals, gap)],fmt(delta,unit),
                 [evidence(city[i]+" matched-date sum",fmt(totals[i],unit),us[i]) for i in (0,1)] + common,higher)
            # A single storm can dominate a sampled total; this is a share of the shared dates only.
            ranked = []
            for i in (0,1):
                series = sorted(matches,key=lambda r:r[i+1],reverse=True)
                if totals[i] > 0 and series[0][i+1] > series[1][i+1]:
                    ranked.append((series[0][i+1]/totals[i]*100, i, series[0]))
            if ranked:
                percentage, i, top = max(ranked)
                peak = top[i+1]
                pct = fmt(percentage,digits=0)+"%"
                make("peak-share",f"One day supplied {pct} of {city[i]}’s matched-date {metric}",
                     f"{city[i]} recorded {fmt(peak,unit)} on {day(top[0])}, out of {fmt(totals[i],unit)} across {scope} "
                     f"in the {city[0]}–{city[1]} comparison.",
                     "Divide that station’s highest shared-date amount by its sum across all common numeric dates. Round the percentage to a whole number.",
                     f"Roughly what share of {city[i]}’s {metric} on {scope} in the {city[0]}–{city[1]} comparison fell on {day(top[0])}?",
                     [f"{p}%" for p in (25,40,75,90) if abs(percentage-p)>7],pct,
                     [evidence(day(top[0]),fmt(peak,unit),us[i]),evidence(city[i]+" matched-date sum",fmt(totals[i],unit),record)]+common,i)
    return out

def halifax_facts(data):
    fields = ["MAX_TEMPERATURE","MEAN_TEMPERATURE","MIN_TEMPERATURE","SNOW_ON_GROUND"]
    if data["fields"] != fields:
        raise ValueError("Daily column layout has changed")
    measures = ["high","mean","low","snow"]
    labels = ["daytime high","daily mean temperature","daily low","snow depth"]
    units = ["°C","°C","°C","cm"]
    by_year = {}
    sources = {}
    for window in data["windows"]:
        year = int(window["year"])
        axis = days(window["from"],window["through"])
        if len(axis) != 42 or axis[0] != f"{year}-02-03" or year in by_year:
            raise ValueError("Unexpected six-week station window")
        rows = {r[0]:[number(r[i],r[i+1]) for i in (1,3,5,7)] for r in window["days"]}
        if len(rows) != len(window["days"]) or not set(rows) <= set(axis):
            raise ValueError("Unexpected local archive date")
        by_year[year] = [(dt, rows.get(dt,[None]*4)) for dt in axis]
        sources[year] = window["source"]
    if sorted(by_year) != list(range(1999,2024)):
        raise ValueError("Expected one window per year for 1999–2023")
    flat = {dt:v for rows in by_year.values() for dt,v in rows}
    edition=data["retrieved"]
    out=[]

    def slug_is_temperature_level(key):
        return key in {"highest-high", "lowest-high", "lowest-low", "mildest-low"}

    def daily(key, series, highest, title, fact, question, method, unit, measure, display, ask_date=False):
        # Series entries are (score, local ISO date); score can be a level, a range, or a change.
        ordered=sorted(series, key=lambda row:row[0],reverse=highest)
        score,dt=ordered[0]
        tied=[d for s,d in ordered if s==score]
        if len(tied)>1 and ask_date:
            raise ValueError("Tied daily ranking needs a value question")
        base=cell(dt,measure)
        info=dict(value=fmt(score,unit),dt=day(dt),places=' and '.join(map(day,tied)),n=f"{len(series):,}",**display(dt))
        answer=day(dt) if ask_date else fmt(score,unit)
        opts=([day(d) for v,d in ordered if v != score] if ask_date else
              magnitude_choices(score,unit,allow_negative=(measure != "snow" and slug_is_temperature_level(key))))
        rows=[evidence(day(d),display(d)["shown"],cell(d,measure)) for _,d in ordered[:4]]
        out.append(card(key,title.format(**info),fact.format(**info)+" "+f"The comparison covers {WINDOW}.",
                        method.format(**info)+" "+POLICY+" "+STATIONS,question.format(**info),opts,answer,base,
                        sources[int(dt[:4])],rows,edition,"groundhog.json"))

    for i, high, slug, words, ask_date in (
        (0,True,"highest-high","highest daytime high",False),
        (0,False,"lowest-high","coldest daytime high",True),
        (2,False,"lowest-low","lowest daily minimum",False),
        (2,True,"mildest-low","warmest daily minimum",True),
        (3,True,"deepest-snow","greatest measured snow depth",False)
    ):
        series=[(v[i],dt) for dt,v in flat.items() if v[i] is not None]
        def show(dt):
            return {"shown":fmt(flat[dt][i],units[i])}
        name=labels[i]
        if ask_date:
            prompt=f"On what date was the {words} recorded in {WINDOW}?"
        else:
            prompt=f"What was the {words} measured in {WINDOW}?"
        daily(slug,series,high,"The six-week sample’s "+words+" was {value}",
              "The station’s "+name+" was {value} on {dt}, the "+("highest" if high else "lowest")+
              " among {n} numeric readings in the study.",prompt,
              "Rank {n} numeric readings of "+name+" over the 25 observation windows.",units[i],measures[i],show,ask_date)

    series=[(v[0]-v[2],dt) for dt,v in flat.items() if v[0] is not None and v[2] is not None]
    def span(dt):
        high,_,low,_=flat[dt]
        return {"shown":f"Low {fmt(low,'°C')} · high {fmt(high,'°C')}","low":fmt(low,"°C"),"high":fmt(high,"°C")}
    for largest, word in ((True,"widest"), (False,"narrowest")):
        daily("daily-range-"+word,series,largest,"The "+word+" daily temperature range in the sample was {value}",
              "On {dt}, Halifax Stanfield recorded a low of {low} and a high of {high}, a spread of {value}.",
              "What was the "+word+" high-to-low temperature spread on a single day in "+WINDOW+"?",
              "Subtract daily low from daily high for each of the {n} dates with both measurements. Rank the unrounded spreads.",
              "°C","high",span)

    for i,rising,slug in ((0,True,"high-jump"),(0,False,"high-drop"),(2,True,"low-jump"),
                           (3,True,"snow-gain"),(3,False,"snow-drop")):
        increasing = "rise" if rising else "drop"
        series=[]
        previous={}
        for rows in by_year.values():
            for (a,va),(b,vb) in zip(rows,rows[1:]):
                if va[i] is not None and vb[i] is not None:
                    score=(vb[i]-va[i]) if rising else (va[i]-vb[i])
                    series.append((score,b))
                    previous[b]=a
        def change(dt):
            prior=previous[dt]
            first,last=fmt(flat[prior][i],units[i]),fmt(flat[dt][i],units[i])
            return {"shown":f"{first} to {last} since {day(prior)}","before":first,"after":last}
        daily(slug,series,True,"A one-day "+increasing+" of {value} in Halifax "+labels[i],
              "The station’s "+labels[i]+" "+("rose" if rising else "fell")+" by {value} from the previous day on {places}.",
              "How large was the biggest "+increasing+" between consecutive "+labels[i]+" readings in "+WINDOW+"?",
              "For each of {n} adjacent pairs, compare the same measurement on successive local dates within a single window. "
              +("Snow depth describes snow on the ground." if i==3 else "Both dates must have a numeric reading."),
              units[i],measures[i],change)

    def run(values,predicate):
        return max((sum(1 for _ in group) for flag,group in groupby(values,predicate) if flag),default=0)

    # A full 42 observations for every field used is necessary to rank seasonal statistics.
    def yearly(slug, indexes, score_fn, largest, title, stat, prompt, operation, unit, ask_year=False):
        eligible={year:[tuple(v[i] for i in indexes) for _,v in rows] for year,rows in by_year.items()
                  if all(v[i] is not None for _,v in rows for i in indexes)}
        ranked=sorted(((score_fn(values),year) for year,values in eligible.items()),key=lambda x:x[0],reverse=largest)
        score,year=ranked[0]
        ties=[y for s,y in ranked if s==score]
        if len(ties)!=1:
            raise ValueError(f"Rank for {slug} is tied")
        digits = 2 if slug.startswith("period-mean-") else 1
        info=dict(value=fmt(score,unit,digits),year=str(year),n=len(ranked))
        answer=str(year) if ask_year else fmt(score,unit,digits)
        opts=([str(y) for v,y in ranked if v!=score] if ask_year else magnitude_choices(score,unit))
        fact=stat.format(**info)+f" The comparison uses the {len(ranked)} windows with all required readings at Halifax Stanfield, each starting February 3 during 1999–2023."
        shown=[(v,y) for v,y in ranked if slug != "first-last-drop" or v > 0][:4]
        rows=[evidence(f"{y} · February 3 through {day(by_year[y][-1][0]).split(',')[0]}",fmt(v,unit,digits),annual_link(y)) for v,y in shown]
        out.append(card(slug,title.format(**info),fact,
                        operation+f" Compare the {len(ranked)} windows with 42 of 42 numeric daily readings for the required measures before rounding. "+POLICY+" "+STATIONS,
                        prompt.format(**info),opts,answer,annual_link(year),sources[year],rows,edition,"groundhog.json"))

    seasonal="among complete 42-day Halifax Stanfield windows beginning February 3 in 1999–2023"
    for up,word in ((True,"warmest"),(False,"coldest")):
        yearly("period-mean-"+word,[1],lambda r:mean([v for v, in r]),up,
               "{year} had the "+word+" six-week average",
               "The average daily mean temperature was {value} in {year}, the "+word+" complete window.",
               "Which year had the "+word+" average daily mean temperature "+seasonal+"?",
               "Average the daily mean temperature across all 42 days.","°C",True)
    yearly("cold-afternoons",[0],lambda r:sum(v<0 for v, in r),True,"{year} had {value} with subzero highs",
           "Daytime highs stayed below freezing on {value} in {year}, the highest count.",
           "How many subzero daytime highs occurred in the {year} window, the highest count "+seasonal+"?",
           "Count days where the maximum temperature was strictly below 0 °C.","days")
    yearly("mild-afternoons",[0],lambda r:sum(v>=10 for v, in r),True,"Halifax reached double digits on {value} in {year}",
           "Highs reached at least 10 °C on {value} in {year}, more than in any other complete window.",
           "Which year had the most days with highs of 10 °C or warmer "+seasonal+"?",
           "Count daily highs of at least 10 °C.","days",True)
    yearly("subzero-spell",[0],lambda r:run([v for v, in r],lambda v:v<0),True,
           "{year} had a run of {value} with highs below freezing",
           "Halifax Stanfield’s high stayed below 0 °C for {value} in a row in {year}, the longest run.",
           "How long was the longest run of daytime highs below freezing "+seasonal+"?",
           "Count the longest uninterrupted sequence of daily highs strictly below 0 °C within each window.","days")
    yearly("cold-night-run",[2],lambda r:run([v for v, in r],lambda v:v<-10),True,
           "The longest run of lows below −10 °C lasted {value}",
           "Daily lows fell below −10 °C on {value} in a row in {year}, the longest such spell.",
           "Which year had the longest run of lows below −10 °C "+seasonal+"?",
           "Find the longest consecutive run of daily minimum temperatures strictly below −10 °C in each window.","days",True)
    for largest,word in ((True,"most"),(False,"fewest")):
        yearly("freeze-thaw-"+word,[0,2],lambda r:sum(hi>0 and lo<0 for hi,lo in r),largest,
               "{year} had the "+word+" days crossing freezing",
               "Temperatures straddled 0 °C on {value} in {year}, the "+word+" such days.",
               "Which year had the "+word+" days with a high above freezing and a low below freezing "+seasonal+"?",
               "Count days with both a maximum above 0 °C and a minimum below 0 °C.","days",True)
    for sign,word in ((1,"rise"),(-1,"drop")):
        yearly("first-last-"+word,[1],lambda r:sign*(mean([v for v, in r[-7:]])-mean([v for v, in r[:7]])),True,
               "The first and last weeks of {year} differed by {value}",
               "In {year}, the last week’s average daily mean was {value} "+("warmer" if sign==1 else "colder")+
               " than the first week’s, the largest "+word+".",
               "What was the largest "+word+" in average daily mean temperature between the first and last weeks "+seasonal+"?",
               "Average days 1–7 and days 36–42 separately. Compare the difference between those averages across the complete periods.","°C")
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout",type=Path,help="local jsdyer/weatherarchive checkout")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    items=pair_facts(snapshot("station-examples.json",args.checkout))+halifax_facts(snapshot("groundhog.json",args.checkout))
    if len({item["id"] for item in items})!=len(items):
        raise ValueError("Duplicate fact ID")
    rendered=json.dumps(items,ensure_ascii=False,indent=2)+"\n"
    if args.check:
        if OUT.read_text(encoding="utf-8")!=rendered:
            raise SystemExit("Weather facts differ from the pinned inputs.")
    else:
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_text(rendered,encoding="utf-8")
    print(f"{len(items)} weather facts")


if __name__=="__main__":
    main()
