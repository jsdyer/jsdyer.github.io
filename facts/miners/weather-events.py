"""Rebuild memorable weather dates from reviewed ECCC climate-daily cells."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'inputs/weather-events-2026-12-06.json'
OUTPUT = ROOT / 'data/weather-events.json'
UNITS = {'MAX_TEMPERATURE': '°C', 'TOTAL_PRECIPITATION': 'mm', 'TOTAL_SNOW': 'cm', 'SNOW_ON_GROUND': 'cm'}


def verify(rows):
    cache = {}
    for row in rows:
        url = row['source']
        if url not in cache:
            with urlopen(url, timeout=45) as response:
                cache[url] = [f['properties'] for f in json.load(response)['features']]
        p, = [p for p in cache[url] if p['LOCAL_DATE'][:10] == row['date']]
        key = row['field']
        if (p['CLIMATE_IDENTIFIER'] != row['station'] or p[key] != row['value']
                or p[key + '_FLAG'] or p['STATION_NAME'] != row['name']):
            raise ValueError(f'Review changed station reading {row}')


def cards(rows):
    def card(slug, title, keys, expected, fact, method, question, options, answer, metric=None):
        cells = [rows[k] for k in keys]
        values = [Decimal(str(c['value'])) for c in cells]
        if values != list(map(Decimal, expected.split())):
            raise ValueError('Review the wording and choices for ' + slug)
        stations = list(dict.fromkeys(c['station'] for c in cells))
        dates = sorted(c['date'] for c in cells)
        query = urlencode(dict(a=stations[0], b=stations[1] if len(stations)>1 else '',
                               **{'from':dates[0]}, through=dates[-1], metric=metric or cells[0]['field']))
        evidence = [dict(label=f"{c['name']} · {c['date']} · {c['field'].lower().replace('_',' ')}",
                         value=f"{c['value']} {UNITS[c['field']]}", url=c['source']) for c in cells]
        return dict(id='weather-events-'+slug, topic='Remarkable weather days', title=title, fact=fact,
                    method=method+' Dates are local to each station.', question=question,
                    options=options, answer=answer, record='https://coolcode.ca/weatherarchive/?'+query,
                    source=cells[0]['source'], publisher='Environment and Climate Change Canada',
                    evidence=evidence, snapshot='ECCC daily observations checked December 6, 2026',
                    input='https://coolcode.ca/facts/inputs/'+INPUT.name)

    return [
        card('lytton','Three hotter days in a row',['l27','l28','l29'],'46.6 47.9 49.6',
             'Lytton RCS recorded highs of 46.6°C, 47.9°C and 49.6°C on three consecutive days in June 2021.',
             'Read the daily maximum temperatures for June 27–29 at climate station 1114746.',
             'How hot did Lytton RCS get on June 29, 2021?', ['42.6°C','46.6°C','49.6°C','47.9°C'],'49.6°C'),
        card('coast','The coast and the canyon',['l29','v29'],'49.6 32.4',
             'On June 29, 2021, the high at Lytton RCS was 17.2°C above the high at Vancouver airport.',
             'Subtract the airport high of 32.4°C from 49.6°C. These are two daily peaks and may have occurred at different hours.',
             'How far apart were the highs at Lytton RCS and Vancouver airport on June 29, 2021?',
             ['7.2°C','17.2°C','12.2°C','22.2°C'],'17.2°C'),
        card('calgary','From summer warmth to September snow',['c7','c8','c9','c10'],'25.8 11.8 1.3 15.1',
             'Calgary airport reached 25.8°C on September 7, 2014. Over the next three days the station recorded 28.2 cm of snowfall.',
             'Add daily snowfall of 11.8, 1.3 and 15.1 cm. Snow can melt or settle between readings. Switch to maximum temperature for September 7.',
             'How much snow fell at Calgary airport over September 8–10, 2014?',
             ['11.8 cm','15.1 cm','21.2 cm','28.2 cm'],'28.2 cm','TOTAL_SNOW'),
        card('snowmageddon','A snowy Friday in St. John’s',['j17','h17'],'76.2 4.4',
             'On January 17, 2020, St. John’s airport recorded 76.2 cm of snowfall. Halifax Stanfield recorded 4.4 cm that day.',
             'Compare daily snowfall at the two airport stations. Both report fresh snow in centimetres.',
             'How much snow fell at St. John’s airport on January 17, 2020?',
             ['76.2 cm','45 cm','4.4 cm','117 cm'],'76.2 cm'),
        card('white-juan','Snowfall and snow on the ground',['w19','w20'],'66 75',
             'Halifax Stanfield recorded 66 cm of snowfall on February 19, 2004. The February 20 reading showed 75 cm of snow on the ground.',
             'Read daily snowfall on February 19 and switch to snow on the ground for February 20. Depth includes older snow and is affected by settling and drifting.',
             'How much fresh snow did Halifax Stanfield record on February 19, 2004?',
             ['34 cm','75 cm','66 cm','10 cm'],'66 cm'),
        card('abbotsford','Two very wet days in the Fraser Valley',['a14','a15','v14','v15'],'100.4 52.4 52.5 47.8',
             'On November 14–15, 2021, Abbotsford airport recorded 152.8 mm of precipitation. Vancouver airport recorded 100.3 mm.',
             'Sum daily total precipitation at each airport over the same two dates. This measures water equivalent.',
             'How much precipitation did Abbotsford airport record over November 14–15, 2021?',
             ['100.3 mm','152.8 mm','52.4 mm','200.6 mm'],'152.8 mm')
    ]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--verify-source', action='store_true')
    args = parser.parse_args()
    rows = json.loads(INPUT.read_text())
    if args.verify_source:
        verify(rows.values())
    output = json.dumps(cards(rows), ensure_ascii=False, indent=2)+'\n'
    if args.check:
        if OUTPUT.read_text() != output:
            raise SystemExit('Weather cards differ from reviewed inputs')
    else:
        OUTPUT.write_text(output)
