"""Extract dated, checkable observations. Retrieval time alone never creates a story."""
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from math import isfinite
from statistics import median
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
import json
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parents[1]/'data/latest-settings.json').read_text())


def number(x):
    return type(x) in (int,float) and isfinite(x)


def utc(value):
    dt=datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError('Expected a timestamp with an offset')
    return dt.astimezone(timezone.utc)


def short(text,limit=125):
    text=' '.join(text.split())
    return text if len(text)<=limit else text[:limit-1].rsplit(' ',1)[0]+'…'


def story(key,when,kind,title,detail,url,source,publisher,weight):
    return dict(key=key,when=when,kind=kind,title=title,detail=detail,url=url,source=source,publisher=publisher,weight=weight)


def votes(fetch):
    by_day=defaultdict(list)
    for v in fetch('voterecord/data/divisions.json')['votes']:
        yes,no,_=v['totals']
        if yes+no:by_day[v['date']].append(v)
    for day,rows in by_day.items():
        v=min(rows,key=lambda r:abs(r['totals'][0]-r['totals'][1]))
        yes,no,paired=v['totals']
        margin=abs(yes-no)
        subject=short(v['subject'])
        title=f'Commons vote {v["number"]} splits {yes} to {no}' if yes and no else f'Commons vote {v["number"]} records {yes} yeas and {no} nays'
        if v['bill']:title+=f' on {v["bill"]}'
        session=v['session']
        yield story(f'{session}-{v["number"]}',day,'House vote',title,
            f'{subject} · {v["outcome"]}. {paired} paired. '+(f'The narrowest margin among {len(rows)} recorded votes that day.' if len(rows)>1 else 'Open the roll to see how each MP voted.'),
            '/voterecord/#'+urlencode({'q':session+' #'+str(v['number'])}),
            'https://www.ourcommons.ca/members/en/votes/'+session.replace('-','/')+'/'+str(v['number']),
            'House of Commons',5 if margin<=5 else 4)


def markets(fetch):
    data=fetch('bankrates/snapshot.json')
    for code in CONFIG['bank_series']:
        row=data['tracks'][code]
        points=[(d,v) for d,v in zip(data['dates'],row['data'],strict=True) if number(v)]
        for i,(day,val) in enumerate(points):
            if i<19:continue
            sample=points[i-19:i+1]
            values=[v for _,v in sample]
            prev=values[-2]
            if val==prev:continue
            url='/bankrates/?'+urlencode(dict(view=row['group'],series=code,compare='',**{'from':sample[0][0]},through=day))
            if code=='V39079':
                title=f'Canada’s policy rate moves from {prev:g}% to {val:g}%'
                detail=f'The previous Bank of Canada observation was on {points[i-1][0]}. Follow the steps in the policy rate chart.'
                weight=5
            else:
                if val not in (max(values),min(values)):continue
                direction='highest' if val==max(values) else 'lowest'
                if val in values[:-1]:continue
                fmt=lambda x:f'C${x:.4f}' if code=='FXUSDCAD' else f'{x:.2f}%'
                label='Canadian price of US$1' if code=='FXUSDCAD' else row['label']
                title=f'{label} reaches {fmt(val)}, its {direction} in 20 readings'
                detail=f'The previous reading was {fmt(prev)}. The 20 published observations since {sample[0][0]} range from {fmt(min(values))} to {fmt(max(values))}.'
                weight=4
            yield story(code+'-'+day,day,'Rate published',title,detail,url,data['source'].split('?')[0].rsplit('/',2)[0]+'/'+code+'/json?start_date='+sample[0][0]+'&end_date='+day,'Bank of Canada',weight)


def borders(fetch):
    groups=defaultdict(list)
    for r in fetch('borderpulse/data/observations.json'):
        if r.get('status')!='numeric' or not number(r.get('lower')) or r['lower']!=r.get('upper'):continue
        groups[utc(r['reported_at']).date()].append(r)
    for day,rows in groups.items():
        r=max(rows,key=lambda x:x['lower'])
        if r['lower']<CONFIG['border_minutes']:continue
        yield story(str(day),r['reported_at'],'Border wait reported',
            f'{r["crossing_name"]} reported a {r["lower"]:g}-minute traveller wait',
            f'At {r["local_time"]} local time, CBSA listed this wait entering Canada. It was the longest exact estimate among {len(rows):,} saved numeric reports for {day} UTC at the time of comparison. The CBSA link shows the latest feed.',
            '/borderpulse/?'+urlencode(dict(crossing=r['crossing'],day=r['local_time'][:10]))+'#quick',r.get('source_url') or 'https://www.cbsa-asfc.gc.ca/bwt-taf/bwt-eng.csv','CBSA wait reports',4 if r['lower']>=60 else 2)


def waves(fetch):
    data=fetch('buoybench/data/ledger.json')
    names={s['id']:s['name'] for s in data['stations']}
    groups=defaultdict(dict)
    for r in data['observations']:
        if r['stationId'] not in names:continue
        points=groups[r['stationId']]
        stamp=utc(r['observedAt'])
        if stamp not in points or utc(r['capturedAt'])>utc(points[stamp]['capturedAt']):
            points[stamp]=r
    for station,points in groups.items():
        # Resolve revisions before filtering. A withdrawn value must not survive.
        points={t:r for t,r in points.items() if number(r['measurements'].get('waveM')) and r['measurements']['waveM']>=0}
        daily={}
        for stamp,r in sorted(points.items()):
            val=r['measurements']['waveM']
            prior=[v['measurements']['waveM'] for t,v in points.items() if stamp-timedelta(hours=24)<=t<stamp]
            if len(prior)<12:continue
            base=median(prior)
            if val<1 or val<base*1.5 or val-base<0.5:continue
            day=stamp.date()
            if day in daily and val<=daily[day][0]:continue
            daily[day]=(val,story(station+'-'+str(day),r['observedAt'],'Buoy observation',
                f'Significant wave height reached {val:g} m at {names[station]}',
                f'The median of {len(prior)} saved readings there in the preceding 24 hours was {base:.2f} m. Select {names[station]} in the buoy explorer to inspect the saved readings.',
                '/buoybench/#station',r['source'],'Environment and Climate Change Canada',5 if val>=3 else 3))
        for _,item in daily.values():yield item


def airports(fetch):
    west,east=CONFIG['airport_pair']
    def temperatures(code):
        data=fetch('flightweather/data/stations/'+code+'.json')
        return {int(r['obsTime']):r['temp'] for r in data['observations'] if r.get('icaoId')==code and number(r.get('temp')) and r.get('metarType')=='METAR'}
    a,b=temperatures(west),temperatures(east)
    daily={}
    for t in sorted(a.keys() & b.keys()):
        stamp=datetime.fromtimestamp(t,timezone.utc)
        gap=abs(a[t]-b[t])
        if gap<CONFIG['airport_gap_c'] or gap<=daily.get(stamp.date(),(0,))[0]:continue
        daily[stamp.date()]=(gap,story(str(stamp.date()),stamp.isoformat(),'Airport observations',
            f'{CONFIG["airport_names"][west]} and {CONFIG["airport_names"][east]} were {gap:g}°C apart',
            f'At the same observation time, {west} reported {a[t]:g}°C and {east} reported {b[t]:g}°C. These are airport temperatures.',
            '/flightweather/?airport='+west+'#workspace',f'https://aviationweather.gov/api/data/metar?ids={west},{east}&format=json&date='+stamp.strftime('%Y%m%d_%H%M'),
            'NOAA Aviation Weather Center',4 if gap>=15 else 2))
    for _,item in daily.values():yield item


def birds(fetch):
    data=fetch('hotspotledger/data/current.json')
    for site in data['sites']:
        key=site['key']
        zone=CONFIG['bird_zones'].get(key)
        if not zone:continue
        by_day={}
        for species in data['records']:
            r=species.get(key)
            if not r or not r.get('valid') or not number(r.get('count')) or r['count']<CONFIG['bird_count']:continue
            day=r['date'][:10]
            if r['count']<=by_day.get(day,(0,))[0]:continue
            when=day
            if len(r['date'])>10:
                local=datetime.fromisoformat(r['date'])
                if local.utcoffset() is None:
                    local=local.replace(tzinfo=ZoneInfo(zone))
                if local.replace(fold=0).utcoffset()==local.replace(fold=1).utcoffset():when=local.isoformat()
            other='east' if key=='west' else 'west'
            by_day[day]=(r['count'],story(key+'-'+day,when,'Bird checklist',
                f'{site["label"]} · {species["name"]} count of {r["count"]:,}',
                f'An eBird checklist in {site["city"]} reported this count. It is one observation and may be revised. Compare the latest species reports at two sites.',
                f'/hotspotledger/?a={key}&b={other}',r['checklist'],'eBird contributors · Cornell Lab of Ornithology',4 if r['count']>=500 else 2))
        for _,item in by_day.values():yield item


def space(fetch):
    captures=fetch('nasa/data/index.json')['captures']
    closest={}
    for c in captures[:CONFIG['space_captures']]:
        if c['status'].get('asteroids')!='ok':continue
        data=fetch('nasa/data/captures/'+c['date']+'.json')
        for r in data['asteroids']:
            if not number(r.get('lunar')) or not number(r.get('km')) or r['km']<=0:continue
            day=utc(r['approach']).date().isoformat()
            if day!=c['date'] or r['km']>=closest.get(day,(float('inf'),))[0]:continue
            closest[day]=(r['km'],story(day,r['approach'],'Calculated close approach',
                f'{r["name"]} · {r["km"]:,.0f} km from Earth',
                f'NASA’s saved orbit estimate put this approach at {r["lunar"]:.2f} times the average Earth–Moon distance. It was the closest listed for this UTC date in the {c["date"]} snapshot.',
                '/nasa/?capture='+c['date']+'#asteroids',r['url'],'NASA JPL',5 if r['lunar']<=1 else 2))
    for _,item in closest.values():yield item


def recalls(fetch):
    data=fetch('recallradar/notices.json.gz')
    groups=defaultdict(list)
    for r in data['rows']:
        if r.get('archived') or not (r.get('url') or '').startswith('https://recalls-rappels.canada.ca/') or not r.get('updated'):continue
        groups[r['updated'],r['org']].append(r)
    for (day,org),rows in groups.items():
        # Group same-issuer updates without inferring the severity of any recall.
        r=max(rows,key=lambda row:(bool(row.get('issue')),str(row['id'])))
        issue=short(r.get('issue') or r.get('category') or '',85).rstrip('.')
        detail=f'The notice lists “{issue}”. ' if issue else ''
        if len(rows)>1:detail+=f'This was one of {len(rows)} notices from {org} with this update date. '
        detail+='Check the original notice for affected products and instructions.'
        issuer=org if org in ('TC','CFIA') else 'other'
        yield story(day+'-'+org,day,'Safety notice updated',short(r['title']),detail,
            '/recallradar/?'+urlencode(dict(issuer=issuer))+'#results-title',r['url'],'Government of Canada recalls',3)


def consultations(fetch):
    groups=fetch('consultationwatch/data/index.json')['groups']
    for group in groups:
        if group['label']!='Accepting input':continue
        for title,_,dept,start,end,_,_,url,_,ref,*rest in fetch('consultationwatch/data/'+group['file']):
            if not url.startswith('https://') or not start or not end or not ref:continue
            yield story(ref,start,'Consultation opened',short(title),
                f'{dept} listed {end} as the end of the comment period. Check the original consultation for changes.',
                '/consultationwatch/?'+urlencode(dict(scope='all',q=ref)),url,'Federal consultation',3)


SOURCES=dict(voterecord=votes,bankrates=markets,borderpulse=borders,buoybench=waves,
             flightweather=airports,hotspotledger=birds,nasa=space,recallradar=recalls,
             consultationwatch=consultations)
