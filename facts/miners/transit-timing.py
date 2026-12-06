"""Reproduce five trip comparisons. Optional source checks re-read ten pinned receipts."""
import argparse
from datetime import datetime, timezone, timedelta
import gzip
import hashlib
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'inputs/transit-timing-2026-12-06.json'
OUT = ROOT / 'data/transit-timing.json'
BASE = 'https://raw.githubusercontent.com/jsdyer/transitreceipt/35db4fbb881de9586934cafb4319c9e1fbf8d2a8/'
SITE = 'https://coolcode.ca/transitreceipt/'
SOURCES = {
    'halifax': ('Halifax Transit', 'https://www.halifax.ca/transportation/halifax-transit/routes-schedules', -4),
    'translink': ('TransLink', 'https://www.translink.ca/about-us/doing-business-with-translink/app-developer-resources/gtfs/gtfs-realtime', -7),
}


def extract(path, target, checkout):
    if checkout:
        raw = (checkout / path).read_bytes()
    else:
        with urlopen(BASE + path, timeout=45) as response:
            raw = response.read()
    receipt = json.loads(gzip.decompress(raw))
    point, = [p for p in receipt['items'] if p['target'] == target]
    return dict(path=path, sha256=hashlib.sha256(raw).hexdigest(),
                receipt={k: receipt[k] for k in ('id','kind','entity','label','captured_at','source_url','source_sha256')},
                point={k: point[k] for k in ('target','value','target_time','method','route','public_route','schedule') if k in point})


def duration(seconds):
    minutes, seconds = divmod(abs(seconds), 60)
    return ' '.join(x for x in (f'{minutes} min' if minutes else '', f'{seconds} sec' if seconds else '') if x) or '0 sec'


def card(key, pair):
    a,b = pair
    r,s = a['receipt'],b['receipt']
    p,q = a['point'],b['point']
    agency = r['entity'].split(':')[0]
    publisher,source,offset = SOURCES[agency]
    zone = timezone(timedelta(hours=offset))
    def clock(seconds):
        return datetime.fromtimestamp(seconds,zone).strftime('%H:%M:%S')
    def saved(row):
        return datetime.fromisoformat(row['captured_at'].replace('Z','+00:00')).astimezone(zone)
    day = saved(r).date().isoformat()
    if (r['entity'] != s['entity'] or p['target'] != q['target'] or saved(s)<=saved(r)
            or r['kind']!='forecast' or any(datetime.fromisoformat(x['target_time'].replace('Z','+00:00')).timestamp()!=x['value'] for x in (p,q))):
        raise ValueError('Check the trip, stop, timestamps and receipt order')
    schedule = p['schedule']['value']
    prediction, other = p['value'], q['value']
    delta = other-prediction
    observation = key in ('bridge','duke','between')
    if observation:
        if s['kind']!='observation' or q.get('method')!='GPS encounter' or other<=saved(r).timestamp():
            raise ValueError('Expected a later GPS sighting')
    elif s['kind']!='forecast':
        raise ValueError('Expected another prediction')
    if (p.get('public_route') or p['route']) != dict(bridge='55',duke='2',revision='90',between='29',carvolth='595')[key]:
        raise ValueError('Check route label')
    evidence = [dict(label='Scheduled arrival',value=clock(schedule)),
                dict(label='Prediction saved at '+saved(r).strftime('%H:%M:%S'),value=clock(prediction),url=BASE+a['path']),
                dict(label='Nearby GPS report' if observation else 'Prediction saved at '+saved(s).strftime('%H:%M:%S'),
                     value=clock(other),url=BASE+b['path'])]
    limit = (' GPS cannot establish boarding or departure time.' if observation else
             ' These two predictions alone cannot establish when the bus arrived.')
    if key=='bridge':
        if not other<schedule<prediction:
            raise ValueError('Check Bridge Terminal ordering')
        title='Was Route 55 really seven minutes early?'
        fact=f'At Bridge Terminal on Dec. 6, 2026, GPS spotted Route 55 {duration(other-schedule)} before schedule. The estimate was {duration(prediction-schedule)} after schedule. Departure is unknown.'
        method=f'At Bay 1, subtract the sighting time from the prediction. The sighting was also {duration(other-schedule)} before the timetable time. This was the first stop on the trip.'
        question='At Bridge Terminal Bay 1 on Dec. 6, 2026, how far ahead of the 09:27:52 prediction was the Route 55 GPS sighting?'
        options=['34 sec',duration(delta),duration(other-schedule),'52 sec']
        correct=1
    elif key=='duke':
        if not schedule==prediction<other:
            raise ValueError('Check Barrington timing')
        title='When the prediction agrees with the timetable'
        fact=f'At Barrington and Duke in Halifax on Dec. 6, 2026, Route 2’s prediction matched the timetable. A nearby GPS report followed {duration(delta)} later.'
        method='Compare the prediction with the scheduled arrival at Bay 5. Subtract that shared time from the GPS report.'
        question='For the 11:56 Route 2 example at Barrington and Duke on Dec. 6, 2026, how did the GPS report compare with the prediction?'
        options=['Exactly on time','50 sec earlier',duration(delta)+' later','5 min later']
        correct=2
    elif key=='revision':
        if delta<=0:
            raise ValueError('Check revision direction')
        title='A moving estimate at Water Street'
        fact=f'On Dec. 5, 2026, Halifax Transit moved one Route 90 arrival estimate at Water Street Terminal {duration(delta)} later between two saved updates.'
        method=f'Subtract the first predicted time from the second. The two forecasts were saved {duration(int((saved(s)-saved(r)).total_seconds()))} apart. The saved time tells you when the estimate was collected.'
        question='How far did the Route 90 estimate move between the 06:52 and 07:00 Halifax captures on Dec. 5, 2026?'
        options=[duration(delta)+' later','8 min 32 sec earlier','2 min 46 sec later','No change']
        correct=0
    elif key=='between':
        if not schedule<other<prediction:
            raise ValueError('Check Water Street ordering')
        title='Later than the timetable, earlier than the prediction'
        fact=f'At Halifax’s Water Street Terminal on Dec. 5, 2026, a Route 29 GPS sighting came {duration(other-schedule)} after schedule and {duration(delta)} before the prediction.'
        method='Compare the same GPS time first with the timetable and then with the saved prediction. The choice of comparison changes the direction of the gap.'
        question='Where did the Route 29 GPS sighting fall relative to the two Water Street times on the evening of Dec. 5, 2026?'
        options=['Before both','After both','Exactly at the predicted time','Between the timetable and prediction']
        correct=3
    elif key=='carvolth':
        if not schedule==prediction<other:
            raise ValueError('Check Carvolth estimates')
        title='A revised estimate in Langley'
        fact=f'At Carvolth Exchange in Langley on Dec. 6, 2026, a Route 595 prediction matched the timetable. A second prediction was later by {duration(delta)}.'
        method='Compare the two estimates for the same Bay 6 visit. No matching sighting was available for this comparison. Gaps in sampling can miss a bus.'
        question='How much later was the second of these two Route 595 predictions at Carvolth Exchange on Dec. 6, 2026?'
        options=['15 sec',duration(delta),'3 min','15 min']
        correct=1
    else:
        raise ValueError(key)
    query = urlencode(dict(agency=agency, entity=r['entity'], day=day, receipt=r['id'], target=p['target']))
    return dict(id='transit-timing-'+key,topic='Bus predictions and sightings',title=title,fact=fact,
                method=method+limit+' This example covers one visit in a sample of stops.',
                question=question,answer=options[correct],options=options,evidence=evidence,
                record=SITE+'?'+query+'#explorer',source=source,publisher=publisher,
                snapshot=f'{day} · {r["label"]} · local time (UTC{offset:+d})',
                input='/facts/inputs/'+INPUT.name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    sources=parser.add_mutually_exclusive_group()
    sources.add_argument('--checkout',type=Path)
    sources.add_argument('--download',action='store_true')
    args=parser.parse_args()
    data=json.loads(INPUT.read_text(encoding='utf8'))
    if data['base']!=BASE:
        raise ValueError('Receipt revision changed')
    if args.checkout or args.download:
        for pair in data['examples'].values():
            for item in pair:
                if extract(item['path'],item['point']['target'],args.checkout)!=item:
                    raise ValueError('Receipt mismatch '+item['path'])
    rendered=json.dumps([card(k,v) for k,v in data['examples'].items()],ensure_ascii=False,indent=2)+'\n'
    if args.check:
        if OUT.read_text(encoding='utf8')!=rendered:
            raise SystemExit('Saved transit facts differ')
    else:
        OUT.write_text(rendered,encoding='utf8')


if __name__=='__main__':
    main()
