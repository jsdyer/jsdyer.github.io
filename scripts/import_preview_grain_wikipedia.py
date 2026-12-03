"""Refresh two offline V2 exhibits from reviewed Prairie Grain and Canada Pulse checkouts."""
import argparse
from datetime import date, timedelta
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "v2/assets/records"
TEMPLATES = ROOT / "templates"
TONES = ['#b8bc84','#d5ad72','#9bb59a','#d8bb89','#89aca1','#b99573','#a6b996','#c7ad80']
LANGUAGES = {'en': 'English', 'fr': 'French'}
DAYS = 7

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

def replace_markers(page, name, contents):
    tag = rf'(<!-- {name} -->).*?(<!-- /{name} -->)'
    replaced, count = re.subn(tag, lambda m: m[1] + contents + m[2], page, flags=re.S)
    if count != 1:
        raise ValueError(f"Missing or duplicate template marker: {name}")
    return replaced

def partition(rows,x,y,w,h):
    if not rows:
        return
    if len(rows) == 1:
        yield rows[0],x,y,w,h
        return
    total = sum(kg for _,kg in rows)
    left,cut = rows[0][1],1
    while cut < len(rows)-1 and abs(left+rows[cut][1]-total/2) < abs(left-total/2):
        left += rows[cut][1]
        cut += 1
    fraction = left/total
    if w >= h:
        yield from partition(rows[:cut],x,y,w*fraction,h)
        yield from partition(rows[cut:],x+w*fraction,y,w*(1-fraction),h)
    else:
        yield from partition(rows[:cut],x,y,w,h*fraction)
        yield from partition(rows[cut:],x,y+h*fraction,w,h*(1-fraction))

def grain(repo):
    data = read(repo/"web/data/grain.json")
    status = read(repo/"web/data/status.json")
    ys = data["years"]
    if len(ys) != status["years"] or ys[-1] != status["last_year"]:
        raise ValueError("Grain edition and status year coverage disagree.")
    crop = data["crops"].index("Canola")
    rows = []
    for station in data["stations"]:
        if station["province"] == "Saskatchewan":
            values = station["years"][-1] or []
            kg = dict(zip(values[::2],values[1::2])).get(crop)
            if kg is not None:
                rows.append((station["name"], kg))
    rows.sort(key=lambda row: (-row[1],row[0]))
    total = sum(kg for _,kg in rows)
    name, quantity = rows[0]
    cells = []
    for (station,kg),x,y,w,h in partition([r for r in rows if r[1]],81,66,376,82):
        selected = ' class="gr-selected"' if station == name else ""
        tone = TONES[sum(map(ord,station))%len(TONES)]
        cells.append(f'<rect x="{x:.4f}" y="{y:.4f}" width="{w:.4f}" height="{h:.4f}" fill="{tone}"{selected}><title>{escape(station)} · {kg / 1000:,.1f} t</title></rect>')
    file = TEMPLATES/'v2-grain.html'
    page = replace_markers(file.read_text(), 'gr:cells', ''.join(cells))
    season = ys[-1][:4]+"–"+ys[-1][-2:]
    def exact(n, places):
        return f'{n / (10**places):,.{places}f}'.rstrip('0').rstrip('.')
    table = ''.join(f'<tr><th scope="row">{escape(station)}</th><td>{exact(kg,6)}</td><td>{exact(kg,3)}</td></tr>' for station,kg in rows)
    page = replace_markers(page,'gr:rows',table)
    equation = (f'{name} reported {exact(quantity,6)} kT ({exact(quantity,3)} t). {exact(quantity,3)} t ÷ '
                f'{exact(total,3)} t across {len(rows)} shipping points × 100 = {100*quantity/total:.2f}%.')
    entries = {"gr-caption":f"Saskatchewan · Canola · {season}", "gr-equation":equation,
               "gr-rows-label":f"Check the {len(rows)} shipping-point source rows", "gr-season":season, "gr-tonnes":f"{quantity/1000:,.1f} t", "gr-share":f"{100*quantity/total:.2f}% of the reported total",
               "gr-total":f"{len(rows)} shipping points · {total/1000:,.1f} t reported."}
    for key,value in entries.items():
        page = re.sub(f'(<[^>]+id="{key}"[^>]*>)[^<]*(</)', lambda m: m[1]+value+m[2], page)
    page = re.sub(r'(<select id="gr-station" disabled><option>)[^<]+(</option>)',lambda m:m[1]+escape(name)+m[2],page)
    page = re.sub(r'(id="gr-year" min="0" max=")\d+(" step="1" value=")\d+(")', lambda m:m[1]+str(len(ys)-1)+m[2]+str(len(ys)-1)+m[3],page)
    query = urlencode(dict(a="Saskatchewan/"+name,b="Saskatchewan/"+rows[1][0],year=ys[-1],crop="Canola"))
    page = re.sub(r'(id="gr-link" href=")[^"]*',lambda m:m[1]+'https://coolcode.ca/prairiegrain/?'+escape(query)+'#province-ledger',page)
    page = re.sub(r'(id="gr-csv" href=")[^"]*',lambda m:m[1]+escape(status['source'],quote=True),page)
    save(ASSETS/"grain.json",data)
    file.write_text(page)

def wiki(repo):
    data = repo/"web/data"
    latest = date.fromisoformat(read(data/"snapshot.json")["report_date"])
    weeks = [("Solar eclipse", date(2024,4,8),3), ("Paris Olympics",date(2024,7,27),3),
             ("Federal election",date(2025,4,28),3), ("Latest saved week",latest,6)]
    months,windows = {},[]
    for caption,focus,pivot in weeks:
        start = focus-timedelta(days=pivot)
        dates = [(start+timedelta(days=i)).isoformat() for i in range(DAYS)]
        days = []
        for day in dates:
            month = day[:7]
            if month not in months:
                path = data/"history"/(month+".json")
                months[month] = {d["date"]:d for d in read(path)["days"]} if path.exists() else {}
            country = months[month].get(day,{}).get("country")
            days.append(None if not country or country.get("articles") is None else country["articles"])
        langs = {}
        for code in LANGUAGES:
            source = [[a for a in day if a['project'] == code+'.wikipedia'] if day is not None else None for day in days]
            titles = sorted({a["title"] for day in source if day is not None for a in sorted(day,key=lambda a:a['rank'])[:5]})
            ids = {title:i for i,title in enumerate(titles)}
            readings = [sorted(([ids[a["title"]],a["rank"],a["views_ceil"]] for a in day if a["title"] in ids),key=lambda a:a[1])
                        if day is not None else None for day in source]
            langs[code] = dict(titles=titles, rows=readings)
        windows.append(dict(name=caption,pivot=pivot,dates=dates,languages=langs))
    payload={"latest":latest.isoformat(),"windows":windows}
    save(ASSETS/"wikipedia.json",payload)
    file = TEMPLATES/'v2-wikipedia.html'
    page = file.read_text()
    ref=windows[0]
    en=ref["languages"]["en"]
    day=en["rows"][ref["pivot"]]
    prev={row[0]:row[1] for row in en["rows"][ref["pivot"]-1]}
    board=[]
    for index,(identifier,rank,count) in enumerate(day[:5]):
        delta=prev.get(identifier)
        diff='—' if delta is None else ('↑ '+str(delta-rank) if delta>rank else '↓ '+str(rank-delta) if delta<rank else '·')
        board.append(f'<li><button type="button" disabled aria-pressed="{str(index==0).lower()}"><b>#{rank}</b><span>{escape(en["titles"][identifier])}</span><small>{diff}</small></button></li>')
    page=replace_markers(page,'wk:board',''.join(board))
    pin,rank,upper=day[0]
    pinned_title = escape(en['titles'][pin])
    stamp = ref['dates'][ref['pivot']]
    movement = f' Previous daily rank #{prev[pin]}, current rank #{rank}.' if pin in prev else ''
    page = replace_markers(page,'wk:key',f'{stamp} UTC · en.wikipedia · {pinned_title}.{movement}')
    query = urlencode(dict(date=stamp,view='country',language='en',q=en['titles'][pin]))
    page = re.sub(r'(id="wk-link" href=")[^"]*',lambda m:m[1]+'https://coolcode.ca/canadapulse/?'+escape(query),page)
    page = re.sub(r'(<p id="wk-detail">).*?(</p>)', lambda m:m[1]+f'Source rank #{rank} · Pageviews upper bound {upper:,}.'+m[2], page)
    page = re.sub(r'(<select id="wk-pin" disabled><option>).*?(</option>)',lambda m:m[1]+pinned_title+m[2],page)
    trail=[]
    for tag,rows in zip(ref['dates'],en['rows']):
        point=next((r for r in (rows or []) if r[0]==pin),None)
        rank='#'+str(point[1]) if point else '—'
        trail.append(f'<button type="button" disabled aria-pressed="{str(tag==ref["dates"][ref["pivot"]]).lower()}"><small>{int(tag[-2:])}</small><b>{rank}</b></button>')
    page=replace_markers(page,'wk:trail',''.join(trail))
    file.write_text(page)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grain",type=Path,help="Path to a reviewed Prairie Grain checkout")
    parser.add_argument("--wikipedia",type=Path,help="Path to a reviewed Canada Pulse checkout")
    args=parser.parse_args()
    if not args.grain and not args.wikipedia: parser.error("Choose at least one checkout.")
    ASSETS.mkdir(exist_ok=True)
    if args.grain: grain(args.grain)
    if args.wikipedia: wiki(args.wikipedia)
