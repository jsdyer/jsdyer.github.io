"""Refresh the lighthouse clocks and HRM lake dive from reviewed tool checkouts."""
import argparse
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from html import escape
import json
import math
from pathlib import Path
import re
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
LIGHTS = ('atl-487', 'atl-486', 'atl-260', 'nl-1', 'nl-100', 'pac-386')
COLOURS = {'R': ('Red', '#ff937c'), 'G': ('Green', '#a2edd1'), 'W': ('White', '#fff0c7')}


def embed(text, tag, markup):
    result, count = re.subn(rf'(<!-- {tag} -->).*?(<!-- /{tag} -->)',
                            lambda m: m[1] + markup + m[2], text, flags=re.S)
    if count != 1:
        raise ValueError(f'Unexpected marker count for {tag}: {count}')
    return result


def compact(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def light_track(item):
    bars = []
    for i in range(math.ceil(30 / item['period'])):
        t = item['period'] * i
        for j, duration in enumerate(item['durations']):
            if t < 30 and j % 2 == 0:
                bars.append(f'<rect x="{t:g}" y="0" width="{min(duration,30-t):g}" height="1" fill="{item["tint"]}"/>')
            t += duration
    return (f'<div class="lh-track"><span>{item["period"]:g} s cycle</span>'
            '<svg viewBox="0 0 30 1" preserveAspectRatio="none" aria-hidden="true">' +
            ''.join(bars) + '<line class="lh-cursor" x1="1.2" x2="1.2" y1="0" y2="1"/></svg></div>')


def lights(checkout):
    source = json.loads((checkout / 'web/data/lights.json').read_text())
    index = {r['id']: r for r in source['lights']}
    items = {}
    for key in LIGHTS:
        row = index[key]
        period = row['period']
        durations = row.get('durations') or ([period / 2] * 2 if row['rhythm'] == 'Iso' else [])
        if not durations or len(durations) % 2 or min(durations) <= 0 or not math.isclose(sum(durations),period):
            raise ValueError(f'Review the exact signal timings for {key}')
        colour, tint = COLOURS[row['colour']]
        name = row['name'].replace(' Light Station & Fog Signal','').replace(' Light Station and Fog Signal','')
        section = source['sections'][row['section']]
        items[key] = dict(name=name, colour=colour, tint=tint, period=period, durations=durations,
                          number=row['number'], official=section['url'], edition=section['correction'],
                          rhythm=row['rhythm'])
    path = ROOT / 'templates/v2-lights.html'
    text = path.read_text()
    for side, selected in zip(('left','right'),LIGHTS):
        opts = ''.join(f'<option value="{k}"{" selected" if k == selected else ""}>{escape(v["name"])}</option>'
                       for k, v in items.items())
        text = embed(text, 'lh:'+side, opts)
    text = embed(text, 'lh:timings', ''.join(light_track(items[k]) for k in LIGHTS[:2]))
    examples = []
    for side,key in zip('ab',LIGHTS[:2]):
        item = items[key]
        phases = ', '.join(f'{duration:g} s {"lit" if i % 2 == 0 else "dark"}' for i,duration in enumerate(item['durations']))
        examples.append(
            f'<p id="lh-proof-{side}">{escape(item["name"])} · LL {escape(item["number"])} · '
            f'{phases}. Section edition {escape(item["edition"])}.</p>'
            f'<div class="dd-proof-links"><a id="lh-source-{side}" href="https://coolcode.ca/lightkeeper/records/{key}/">'
            f'{escape(item["name"])} in Lightkeeper</a><a id="lh-official-{side}" href="{escape(item["official"])}">'
            f'Coast Guard table · LL {escape(item["number"])}</a></div>')
    text = embed(text,'lh:evidence','\n    '.join(examples))
    text = embed(text, 'lh:credit', escape(source['attribution']) +
                 ' <a href="'+escape(source['licence'])+'">Licence</a> · <a href="https://notmar.gc.ca/list-lights">Official List of Lights</a>.')
    text = re.sub(r'(<script type="application/json" id="lh-data">).*?(</script>)',
                  lambda m: m[1] + compact(items).replace('<',r'\u003c') + m[2], text, flags=re.S)
    path.write_text(text)


def lake_bands(rows, column):
    tones = ((200,135,69),(198,184,146),(132,210,196),(162,232,234))
    deepest = max(r[0] for day in rows for r in day)
    bands = []
    for i, day in enumerate(rows):
        by_depth = defaultdict(list)
        for row in day:
            if row[column] is not None:
                by_depth[row[0]].append(row[column])
        for depth, readings in by_depth.items():
            for n, value in enumerate(readings):
                t=max(0,min(3,value/15*3))
                j=min(2,int(t))
                colour=','.join(str(math.floor(a + (b-a)*(t-j)+.5)) for a,b in zip(tones[j],tones[j+1]))
                width=111/len(readings)
                bands.append(f'<rect x="{49+170*i+n*width:g}" y="{19+138*depth/deepest-1.35:g}" '
                             f'width="{max(.5,width-.4):g}" height="2.7" fill="rgb({colour})"/>')
    return ''.join(bands), deepest


def lakes(checkout):
    source = json.loads((checkout / 'web/data/profiles.json').read_text())
    stations = {}
    for record in source['stations']:
        visits = defaultdict(list)
        for day,depth,oxygen,temp,_ in record['values']:
            visits[day].append([depth,oxygen,temp])
        if len(visits)>=2:
            stations[record['code']] = dict(name=record['name'],visits=visits)
    path = ROOT / 'v2/assets/lake-readings.json'
    payload = compact(dict(retrieved=source['retrieved'],stations=stations))+'\n'
    path.write_text(payload)
    template = ROOT / 'templates/v2-lakes.html'
    text = template.read_text()
    visits = stations['BAN_SD']['visits']
    pair = [visits['2023-04-18'],visits['2023-08-14']]
    bands, deepest = lake_bands(pair,1)
    text = embed(text,'lv:bands',bands)
    depths = sorted({row[0] for day in pair for row in day})
    idx = depths.index(10)
    text = re.sub(r'(id="lv-depth" type="range" min="0" max=")\d+(" value=")\d+',
                  lambda m: m[1]+str(len(depths)-1)+m[2]+str(idx),text)
    ticks = ''.join(f'<text x="33" y="{22+138*i/4:g}">{deepest*i/4:g} m</text>' for i in range(5))
    text = re.sub(r'(<g id="lv-scale"[^>]*>).*?(</g>)',lambda m:m[1]+ticks+m[2],text)
    text = re.sub(r'(id="lv-probe" transform="translate\(0 )[^)]+',lambda m:m[1]+f'{19+138*10/deepest:g}',text)
    for side,day in zip('ab',pair):
        values=[r for r in day if r[0]==10]
        reading=' / '.join(' · '.join(f'{val:g} {unit}' if val is not None else 'Unreported'
                                     for val,unit in zip(row[1:],['mg/L','°C'])) for row in values)
        text=re.sub(rf'(<span id="lv-reading-{side}">).*?(</span>)',lambda m:m[1]+reading+m[2],text)
    text=re.sub(r'data-file="lake-readings.json[^"]*"',
                'data-file="lake-readings.json?v='+sha256(payload.encode()).hexdigest()[:12]+'"',text)
    text=embed(text,'lv:edition',escape(source['retrieved']))
    dates = [date.fromisoformat(d) for d in ('2023-04-18','2023-08-14')]
    matches = ' OR '.join(f"(MON_DATE >= DATE '{d}' AND MON_DATE < DATE '{d + timedelta(days=1)}')" for d in dates)
    url = ('https://services2.arcgis.com/11XBiaBYA9Ep0yNJ/arcgis/rest/services/'
           'LakeWatchers_OD_View/FeatureServer/43/query?' + urlencode({
               'where': f"MONLOCID='BAN_SD' AND SAMPTYPE='D' AND DEPTH=-10 AND ({matches})",
               'outFields': 'MONLOCID,MON_DATE,DEPTH,DO,TEMP,INSTRUMT,OBJECTID',
               'returnGeometry': 'false', 'f': 'pjson'}))
    text = re.sub(r'(<a id="lv-official" href=")[^"]*', lambda m: m[1] + escape(url,quote=True), text)
    template.write_text(text)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('lightkeeper',type=Path)
    p.add_argument('lakeprofiles',type=Path)
    args=p.parse_args()
    lights(args.lightkeeper)
    lakes(args.lakeprofiles)
