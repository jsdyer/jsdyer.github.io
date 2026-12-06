"""Reproduce five IPv4 facts using a dated extract of three ASN Canada profiles."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = 'inputs/ip-ranges-2026-12-06.json'
OUTPUT = ROOT/'data/ip-ranges.json'
PIN = '3abf69df5d8a0c5ad64a6a52c32735b7d6d2384b'
DB = 'https://db-ip.com/db/download/ip-to-city-lite'
NRO = 'https://ftp.ripe.net/pub/stats/ripencc/nro-stats/latest/'
BASE = 'https://coolcode.ca/'
ASNS = ['852', '577', '812']


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def extract(checkout):
    folder = checkout/'web/data'
    meta = read(folder/'footprint.json')
    rows = {}
    for key in ASNS:
        filename = f'footprint-{int(key)%meta["shards"]}.json'
        rows[key] = read(folder/filename)[key]
    return dict(source='https://github.com/jsdyer/asn-canada/tree/'+PIN+'/web/data',
                attribution='IP Geolocation by DB-IP https://db-ip.com · City Lite, aggregated by ASN under CC BY 4.0 https://creativecommons.org/licenses/by/4.0/',
                routing='https://ris.ripe.net/docs/ris-whois/', registry=NRO, edition=meta, networks=rows)


def share(n,total):
    return f'{100*n/total:.1f}%'


def cards(data):
    meta = data['edition']
    rows = data['networks']
    for row in rows.values():
        for group in ('cities','countries','regions','decades'):
            if sum(row[group].values()) != row['total']:
                raise ValueError('Grouped address counts do not reconcile')
    tel, bell, rogers = (rows[k] for k in ASNS)
    result = []

    def add(key, asn, group, title, fact, method, question, options, answer, evidence):
        geo = group != 'decades'
        source = DB if geo else NRO
        publisher = 'DB-IP City Lite and RIPE RIS' if geo else 'Number Resource Organization and RIPE RIS'
        snapshot = 'RIS routes '+meta['routes']+' · '+('DB-IP '+meta['month'] if geo else 'NRO '+meta['registry'])
        method += ' Overlapping routes count once within each network.'
        if geo:
            method += ' DB-IP estimates locations for ranges. A label can be a default and cannot identify subscribers.'
        else:
            method += ' A registry date can precede a transfer and cannot show when the current network began using the range.'
        result.append(dict(
            id='ip-ranges-'+key, topic='Canadian IPv4 ranges', title=title, fact=fact,
            method=method, question=question, options=options, answer=answer,
            record=BASE+f'asn-canada/?network={asn}&breakdown={group}#footprint',
            publisher=publisher, source=source, snapshot=snapshot, input=BASE+'facts/'+INPUT,
            evidence=[dict(label=k,value=f'{v:,}' if isinstance(v,int) else v) for k,v in evidence]
                     + [dict(label='Saved network totals',value='December 2026 edition',url=data['source'])]))

    old = tel['decades']['1980s']
    add('eighties','852','decades','How far back do the registry dates go?',
        f'Of the IPv4 addresses visible under TELUS AS852 on Dec 4, 2026, {old:,} fall in ranges with registry dates in the 1980s.',
        'Read the 1980s row in the December 6 registry match. Addresses without a usable date stay in the total.',
        'How many IPv4 addresses in the December 2026 TELUS AS852 snapshot have registry dates in the 1980s?',
        ['512','8,192',f'{old:,}','2,339,840'],f'{old:,}',
        [('1980s',old),('1990s',tel['decades']['1990s']),('No usable date',tel['decades']['Unlabelled']),('All AS852 addresses',tel['total'])])

    n = rogers['decades']['2000s']
    pct = share(n,rogers['total'])
    add('rogers','812','decades','One decade accounts for almost nine in ten',
        f'In the Dec 4, 2026 routing snapshot, {pct} of Rogers AS812 IPv4 space falls in ranges with registry dates from 2000 through 2009.',
        'Divide the address count for the 2000s by all distinct AS812 IPv4 addresses. Round to one decimal place.',
        'Which registry decade accounts for almost nine in ten Rogers AS812 IPv4 addresses in the December 2026 snapshot?',
        ['1980s','1990s','2000s','2010s'],'2000s',
        [('Dates in the 2000s',n),('All AS812 addresses',rogers['total']),('Share',pct)])

    bc, ab = (tel['regions'][k] for k in ('British Columbia','Alberta'))
    pct = share(bc+ab,tel['total'])
    add('west','852','regions','Two provinces account for more than four in five',
        f'DB-IP places {pct} of TELUS AS852 IPv4 addresses in British Columbia or Alberta in the December 2026 comparison.',
        'Add the two province counts and divide by the full network total, including addresses labelled outside Canada.',
        'What share of TELUS AS852 IPv4 addresses did DB-IP place in B.C. or Alberta in December 2026?',
        ['29.0%','53.8%',pct,'99.4%'],pct,
        [('British Columbia',bc),('Alberta',ab),('Combined',bc+ab),('All AS852 addresses',tel['total'])])

    ottawa = bell['cities']['Ottawa, Ontario, CA']
    add('ottawa','577','cities','One city label covers over a million addresses',
        f'DB-IP gives {ottawa:,} Bell AS577 IPv4 addresses the Ottawa label in December 2026, or {share(ottawa,bell["total"])} of its visible space.',
        'Compare the exact Ottawa label with the full AS577 total. The city view keeps neighbourhood labels separate and pools smaller entries.',
        'Which DB-IP city label appears on more than a million Bell AS577 IPv4 addresses in the December 2026 snapshot?',
        ['Ottawa','Montréal','Vancouver','Halifax'],'Ottawa',
        [('Ottawa label',ottawa),('All AS577 addresses',bell['total']),('Share',share(ottawa,bell['total']))])

    us,fr = (tel['countries'][k] for k in ('US','FR'))
    add('france','852','countries','A Canadian network with a French location label',
        f'In December 2026, DB-IP places {us+fr:,} TELUS AS852 IPv4 addresses outside Canada. Of those, {fr:,} carry a France label.',
        'Read the two country labels outside Canada and add their counts. A Canadian ASN registration alone says little about where traffic travels.',
        'Alongside Canada and the United States, which country label appears in the December 2026 DB-IP match for TELUS AS852?',
        ['Argentina','France','Ireland','Japan'],'France',
        [('Canada',tel['countries']['CA']),('United States',us),('France',fr),('All AS852 addresses',tel['total'])])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--checkout',type=Path,help='ASN Canada checkout at '+PIN)
    args = parser.parse_args()
    path = ROOT/INPUT
    data = extract(args.checkout) if args.checkout else read(path)
    def save(target,obj):
        text = json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
        if args.check:
            if target.read_text(encoding='utf-8') != text:
                raise SystemExit(f'Review changed edition: {target}')
        else:
            target.write_text(text,encoding='utf-8')
    if args.checkout:
        save(path,data)
    save(OUTPUT,cards(data))
