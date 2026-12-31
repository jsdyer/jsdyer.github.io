"""Render the 2026-12-30 Field Notes previews from the published CSVs. By Jeffrey Dyer."""
import csv
from datetime import date, datetime
from html import escape
import os
from pathlib import Path
import re

from playwright.sync_api import sync_playwright


NOTES = Path(__file__).resolve().parents[2] / 'field-notes'
STYLE = """
*{box-sizing:border-box}
body{margin:0;width:1200px;height:630px;background:var(--ground);color:white;display:grid;
     grid-template-rows:62px 164px 1fr 72px;padding:34px 58px 27px;
     font:29px/1.2 var(--sans);font-variant-numeric:tabular-nums}
header,footer,.line,.stops,.entry{display:flex;align-items:center;justify-content:space-between;gap:20px}
header{border-bottom:2px solid #ffffff42;padding-bottom:17px;font-size:26px}
header b{font-size:31px;letter-spacing:-.9px}
header i{background:var(--hot);color:var(--ground);padding:4px 10px 7px;margin-right:14px;
         border-radius:9px;letter-spacing:-3px;font:700 25px var(--mono)}
header span,footer{color:var(--mark)}
section,article{display:flex;flex-direction:column;justify-content:center;min-width:0}
section{padding-top:16px}
h1{white-space:nowrap;font:500 75px/1.12 var(--serif);letter-spacing:-2.1px;margin:8px 0 0}
small{color:var(--mark);font:600 24px/1.2 var(--mono);letter-spacing:.5px;text-transform:uppercase}
article{padding:0 0 17px;gap:19px}
footer{border-top:2px solid #ffffff42;padding-top:10px;font-size:27px;white-space:nowrap}
b{font-weight:700}.line{font-size:32px}
.line b,.halves b{font-size:42px;letter-spacing:-.9px;color:var(--mark)}
.hot b,.hot .line b,.gap b{color:var(--hot)}
.track{height:27px;background:#ffffff22;margin-top:8px;border-radius:4px;overflow:hidden}
.track i{display:block;height:100%;background:var(--mark)}
.hot .track i,.hot i{background:var(--hot)}
.halves{display:grid;grid-template-columns:1fr 1fr;column-gap:36px}
.halves>div{border-left:6px solid var(--mark);padding:8px 0 8px 24px;display:grid;gap:7px}
.halves>div.hot{border-color:var(--hot)}
.halves strong{font-size:76px;letter-spacing:-2.9px;line-height:1.06}
.halves span{font-size:28px}
.ticks{display:flex;align-items:flex-end;height:228px;gap:12px}
.tick{flex:1;display:grid;justify-items:center;gap:11px}
.tick i{background:var(--mark);width:100%;border-radius:4px 4px 0 0}
.tick.hot i{background:var(--hot)}
.tick b{font-size:32px;white-space:nowrap}
.tick span{font-size:24px}
.stops{display:grid;grid-template-columns:1fr 415px 1fr;gap:22px;text-align:center}
.stop,.gap{display:flex;flex-direction:column;align-items:center;gap:12px}
.stop b{font-size:43px;line-height:1.15}
.stop span,.gap span{font-size:28px;color:var(--mark);white-space:nowrap}
.gap b{font-size:58px;white-space:nowrap;letter-spacing:-1.8px}
.gap i{height:20px;width:100%;position:relative;
       background:linear-gradient(var(--hot),var(--hot)) center/100% 4px no-repeat}
.gap i:before,.gap i:after{content:'';position:absolute;width:18px;height:18px;top:1px;
                         background:var(--hot);border-radius:50%}
.gap i:before{left:0}.gap i:after{right:0}
.entry{display:grid;grid-template-columns:198px 1fr 177px;gap:26px;font-size:32px}
.entry .track{margin-top:0}.entry b{text-align:right}
.double{display:grid;grid-template-columns:190px 1fr 1fr;gap:23px 42px;align-items:center}
.double .line{font-size:29px}.double .line b{font-size:36px}.double .track{height:20px}
.double strong{font-size:30px}
.checks{display:grid;grid-template-columns:235px repeat(4,1fr);gap:12px}
.checks span,.checks b,.checks strong{font-size:27px;line-height:1;padding:15px 0;text-align:center}
.checks strong{text-align:left;font:600 26px var(--mono)}
.checks b{background:var(--mark);color:var(--ground);border:2px solid var(--mark);border-radius:6px}
.checks .absent{background:transparent;color:var(--hot);border:2px dashed var(--hot)}
.gate{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.gate div{border-top:6px solid var(--mark);padding:22px 0 12px;display:grid;gap:10px}
.gate .hot{border-color:var(--hot)}.gate b{font-size:48px;letter-spacing:-1.5px}
.gate span{font-size:30px}
"""


def rows(slug, name='data.csv'):
    with (NOTES / slug / name).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def track(fraction):
    assert 0 <= fraction <= 1
    return f'<div class="track"><i style="width:{fraction:.5%}"></i></div>'


def bar(label, text, fraction, hot=False):
    return (f'<div class="{"hot" if hot else ""}"><div class="line"><span>{label}</span>'
            f'<b>{text}</b></div>{track(fraction)}</div>')


def timeline(left, start, gap, unit, right, end):
    return (f'<div class="stops"><div class="stop"><b>{left}</b><span>{start}</span></div>'
            f'<div class="gap"><b>{gap}</b><i></i><span>{unit}</span></div>'
            f'<div class="stop"><b>{right}</b><span>{end}</span></div></div>')


def stories():
    slug = 'vancouver-richards-parking-tickets'
    r = rows(slug)[-1]
    total, issued = int(r['records']), int(r['IS'])
    assert int(r['year']) == 2025 and total == sum(int(r[k]) for k in ('IS','VA','WR','VS'))
    yield (slug, 'rail', 'Vancouver  /  800 block of Richards Street  /  2025',
           'One block, two parking rankings',
           bar('All parking records', f"{total:,}  ·  #{r['rank_all']}", 1) +
           bar('Tickets marked issued', f"{issued:,}  ·  #{r['rank_IS']}", issued/total, True),
           'How the block ranks citywide depends on which records count.')

    slug = 'counterfeit-toonies-29-coins'
    lots = rows(slug,'lots.csv')
    local = sum(int(r['coins']) for r in lots)
    national = int(next(r for r in rows(slug) if r['year']=='2023')['toonie_seized'])
    assert len(lots) == 2 and [r['when'] for r in lots] == ['', '2023-02-07']
    yield (slug, 'sky', 'Canada  /  Counterfeit $2 coins  /  2023',
           f'Two toonie counts, {national-local} coins apart',
           f'<div class="halves"><div><b>Two Quebec lots</b><strong>{local:,}</strong>'
           f'<span>{int(lots[0]["coins"]):,} + {int(lots[1]["coins"]):,} coins</span></div>'
           f'<div class="hot"><b>Canadian total</b><strong>{national:,}</strong>'
           '<span>Counterfeit toonies seized</span></div></div>',
           'The totals alone cannot establish whether the Canadian count includes either lot.')

    slug = 'ottawa-reddit-x-advertising'
    r = rows(slug)[-1]
    a,b = int(r['Reddit']),int(r['X'])
    yield (slug, 'leaf', 'Government of Canada  /  '+r['fiscal_year'],
           'Federal ad spending on Reddit and X',
           bar('Reddit',f'${a:,}',1) + bar('X',f'${b:,}',b/a,True),
           'Advertising purchased through the federal agency of record, in Canadian dollars.')

    slug = 'canadian-payphone-revenue'
    series = rows(slug)
    ticks = ''
    for i,r in enumerate(series):
        cents = float(r['cents_per_day'])
        label = f"{cents/100:.2f}" if i == 0 else f'{round(cents)}¢' if r == series[-1] else ''
        if i == 0:
            label = '$' + label
        ticks += (f'<div class="tick {"hot" if r==series[-1] else ""}"><b>{label}</b>'
                  f'<i style="height:{cents*.94:.2f}px"></i><span>{r["year"]}</span></div>')
    yield (slug, 'corn', 'Canada  /  Large incumbent telephone companies',
           f'A payphone averaged {round(cents)}¢ a day in {series[-1]["year"]}',
           f'<div class="ticks">{ticks}</div>',
           'Average revenue per payphone divided by the number of days in each year.')

    slug = 'toronto-warming-centres-83'
    r = rows(slug)[0]
    assert r['date'] == '2026-12-22' and r['website_occupied'] == r['program_occupied']
    yield (slug,'sea','Toronto  /  Warming centres  /  December 22, 2026',
           f'{r["website_occupied"]} guests, two capacities',
           ''.join(bar(label, f"{r[k+'_occupied']} of {r[k+'_capacity']}",
                       int(r[k+'_occupied'])/int(r[k+'_capacity']), k=='program')
                   for k,label in [('website','City website'),('program','Program file')]),
           'Each bar shows the occupied share of the capacity in that historical record.')

    slug = 'willoughby-active-map'
    files = rows(slug)
    projects = sorted({r['project'] for r in files})
    days = [7,8,16,29]
    grid = '<div class="checks"><strong>Project</strong>'+''.join(f'<span>Dec {d}</span>' for d in days)
    for project in projects:
        grid += f'<strong>{escape(project)}</strong>'
        for d in days:
            subset = [r for r in files if r['project']==project and r['checked_utc'].startswith(f'2026-12-{d:02}')]
            assert len(subset)==2 and len({r['map_listed'] for r in subset})==1
            assert all(r['last_status']=='ACTIVE' for r in subset)
            grid += '<b>2 listed</b>' if subset[0]['map_listed']=='1' else '<b class="absent">2 absent</b>'
    yield (slug,'ink','Willoughby  /  Township of Langley  /  2026',
           'Four files left the map marked ACTIVE',grid+'</div>',
           'These checks show when we saw each file missing. The reason is unknown.')

    slug = 'translink-new-years-eve-tap-out'
    # The CSV compares published last departures. The tap rule and fare window come from
    # https://buzzer.translink.ca/2026/12/how-to-ride-transit-free-on-new-years-eve
    # https://www.translink.ca/rider-guide/holiday-guide
    service = rows(slug)
    assert [int(r['original_gap_minutes']) for r in service] == [12, 3, 1, 0, 0]
    assert all(r['confirmed_departure_pt'] == r['holiday_schedule_as_seen_2026_12_30'] for r in service)
    yield (slug,'dusk','SkyTrain and SeaBus  /  Metro Vancouver  /  December 31, 2026',
           'New Year’s Eve transit goes free at 5 p.m.',
           '<div class="gate"><div><span>Tapped in before 5 p.m.?</span><b>Tap out as usual</b></div>'
           '<div class="hot"><span>Starting during free hours?</span><b>No tap needed</b></div></div>',
           'Check TransLink’s holiday schedules for the final departure to your destination.')

    slug = 'route-555-crowded-direction'
    r = next(r for r in rows(slug) if r['route']=='555')
    chart = '<div class="double">'
    for peak,label in [('am','Morning'),('pm','Afternoon')]:
        chart += f'<strong>{label}</strong>'
        for k in ('B','A'):
            load = float(r[peak+'_'+k+'_pct'])
            chart += bar(escape(r['direction_'+k])+'bound',f'{load:.1f}%',load/100, k=='A')
    yield (slug,'rail','TransLink  /  Fall 2025 weekdays',
           'Route 555’s busier direction flips',chart+'</div>',
           'Average peak load factors by direction. Each full bar represents 100% of capacity.')

    slug = 'ottawa-halifax-freenets'
    a,b = [r for r in rows(slug) if r['milestone'].endswith(' opening')]
    first,last = [date.fromisoformat(r['when']) for r in (a,b)]
    gap = (last-first).days
    yield (slug,'leaf','Canadian community networks  /  1993–94',
           f'Two FreeNets opened {gap} days apart',
           timeline(escape(a['network']),first.strftime('%B %-d, %Y'),f'{gap} days','between openings',
                    escape(b['network']),last.strftime('%B %-d, %Y')),
           'Ottawa’s formal opening and Halifax’s public opening mark the two dates.')

    slug = 'dettah-ice-road-three-winters'
    chart = ''
    seasons = rows(slug)
    maximum = max(int(r['elapsed_days']) for r in seasons)
    for r in seasons[-3:]:
        days = (date.fromisoformat(r['closing'])-date.fromisoformat(r['opening'])).days
        assert days == int(r['elapsed_days'])
        chart += (f'<div class="entry {"hot" if r == seasons[-1] else ""}"><span>{r["season"]}</span>'
                  f'{track(days/maximum)}<b>{days} days</b></div>')
    yield (slug,'sea','Northwest Territories  /  Yellowknife to Dettah',
           'Three winters on the Dettah ice road',chart,
           'Elapsed time from the opening date to the closing date, excluding the closing day.')

    slug = 'fireballs-eight-minutes-apart'
    reports = rows(slug)
    times = sorted(datetime.fromisoformat(r['peak_utc']) for r in reports)
    gap,first,last = min((b-a,a,b) for a,b in zip(times,times[1:]))
    minutes,seconds = divmod(int(gap.total_seconds()),60)
    second = next(r for r in reports if r['peak_utc'] == last.isoformat(sep=' '))
    assert not second['latitude_deg'] and not second['longitude_deg']
    yield (slug,'sky','Fireball observations  /  '+first.strftime('%B %-d, %Y'),
           'How close were two fireball peaks?',
           timeline(first.strftime('%H:%M:%S'),'First peak, UTC',f'{minutes} min {seconds} s',
                    'between peaks',last.strftime('%H:%M:%S'),'Second peak, UTC'),
           'The smallest time gap in this sample. The second location is unknown.')


def main():
    # Use only local palettes and data. No page scripts, source requests or site analytics.
    base = (NOTES/'notes.css').read_text(encoding='utf-8')
    palette = ''.join((NOTES/f).read_text(encoding='utf-8') for f in ('paired.css','records.css'))
    css = re.search(r':root\s*\{[^}]+\}',base).group(0)
    css += ''.join(re.findall(r'body\.\w+\s*\{--accent:[^}]+\}',palette)) + STYLE
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        page = browser.new_page(viewport={'width':1200,'height':630})
        for slug,theme,tag,title,visual,note in stories():
            page.set_content(f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{css}</style>'
                             f'<body class="{theme}"><header><b><i>&gt;_</i> CoolCode.ca • Field Notes</b>'
                             f'<span>By Jeffrey Dyer</span></header><section><small>{escape(tag)}</small>'
                             f'<h1>{escape(title)}</h1></section><article>{visual}</article>'
                             f'<footer>{escape(note)}</footer></body></html>')
            problems = page.evaluate("""() => {
              for (const el of document.querySelectorAll('h1,footer')) {
                let size = parseFloat(getComputedStyle(el).fontSize);
                const min = el.matches('h1') ? 50 : 24;
                while(el.scrollWidth>el.clientWidth && size>min)el.style.fontSize=--size+'px';
              }
              if (!getComputedStyle(document.body).getPropertyValue('--ground')) return ['missing theme'];
              return [...document.querySelectorAll('body,header,h1,article,footer,article *')].filter(el=>{
                const rect = el.getBoundingClientRect();
                return rect.bottom>630 || rect.top<0 || rect.left<0 || rect.right>1200 ||
                    el.scrollWidth>el.clientWidth+1 || el.scrollHeight>el.clientHeight+1;
              }).map(el=>el.tagName+' '+el.className);
            }""")
            assert not problems, (slug,problems)
            page.screenshot(path=NOTES/slug/'share.png')
            print(slug, title)
        browser.close()


if __name__ == '__main__':
    main()
