"""Rebuild seven questions from two hash-checked, pinned Elections Canada extracts."""
import argparse
from collections import Counter
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/party-contributions.json'
BASE = 'https://raw.githubusercontent.com/jsdyer/donationradar/e2cb37ec30622b2741456325684c876afb54253b/'
INDEX = 'data/current.json'
DIGEST = '980058ec17026da10f4a56815045cb84646e0231e4c31383d865b4ba6072a094'
TOOL = 'https://coolcode.ca/donationradar/'


def money(cents):
    return f'${Decimal(cents)/100:,.2f}'


def share(a, b):
    return f'{100 * Decimal(a) / b:.1f}%'


def mine(checkout):
    def read(path, digest):
        if checkout:
            raw = (checkout / path).read_bytes()
        else:
            with urlopen(BASE + path, timeout=60) as response:
                raw = response.read()
        if path.endswith('.gz'):
            raw = gzip.decompress(raw)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f'Unexpected saved edition for {path}')
        return json.loads(raw, parse_float=Decimal)

    data = read(INDEX, DIGEST)
    shard = next(x for x in data['source_shards'] if x['version']=='reviewed' and x['province']=='UNKNOWN')
    pooled = read(shard['file'], shard['sha256'])
    if not all(x['kind']=='ordinary' and x['contributor'].startswith(('Contributions of $20 or less/', 'Contributions of $200 or less/')) for x in pooled):
        raise ValueError('Review the labels on rows without a province')
    largest = max(pooled, key=lambda x:x['amount'])
    if not largest['contributor'].startswith('Contributions of $200 or less/'):
        raise ValueError('Check the largest grouped row')
    rows = data['aggregates']
    reviewed = [x for x in rows if x['version']=='reviewed' and x['kind']=='ordinary']
    submitted = [x for x in rows if x['version']=='submitted' and x['kind']=='ordinary']
    directed = [x for x in rows if x['version']=='reviewed' and x['kind']=='directed']
    count = lambda group: sum(x['rows'] for x in group)
    total = lambda group: sum(x['amount_cents'] for x in group)
    regions, parties, bins = Counter(), Counter(), Counter()
    for x in reviewed:
        regions[x['province']] += x['amount_cents']
        parties[x['entity']] += x['amount_cents']
        bins.update(x['distribution'])
    if sum(x['amount']*100 for x in pooled) != regions['UNKNOWN'] or sum(bins.values()) != count(reviewed):
        raise ValueError('Regional or amount totals disagree')
    first, second = parties.most_common(2)
    if first[0] != 'Conservative Party of Canada' or regions['BC'] <= regions['AB']:
        raise ValueError('Review the party and regional comparisons')
    small = bins['0–19.99'] + bins['20–99.99']
    diff = total(reviewed) - total(submitted)
    cards = []

    def add(key, title, fact, method, question, options, correct, evidence, route):
        cards.append(dict(id='party-contributions-'+key, topic='Federal party contributions',
                          title=title, fact=fact, method=method, question=question,
                          answer=options[correct], options=options,
                          evidence=[dict(label=k,value=v) for k,v in evidence],
                          record=TOOL+route, source=data['sources'][2]['url'],
                          publisher='Elections Canada',
                          snapshot='2023 registered-party annual returns checked December 4, 2026',
                          input=BASE+INDEX))
        return cards[-1]

    row = add('pooled', 'A multimillion-dollar row made of small contributions',
        f'In Canada’s reviewed 2023 federal returns, one {money(largest["amount"]*100)} Conservative Party row combines contributions of $200 or less.',
        'Open the reviewed ordinary rows with no province. Read the contributor label on the largest row. It groups smaller amounts, so the total cannot be attributed to a single donor.',
        'What does the $7.49 million row in the Conservative Party’s reviewed 2023 return represent?',
        ['A leadership campaign', 'Contributions of $200 or less grouped together', 'A single contribution', 'The entire party total'], 1,
        [('Party',largest['entity']), ('Reported label',largest['contributor'].split('/')[0]), ('Grouped amount',money(largest['amount']*100))],
        '?province=UNKNOWN#pooled-note')
    row['evidence'][1]['url'] = BASE+shard['file']
    add('province', 'What a provincial map would miss',
        f'In Canada’s reviewed 2023 federal party returns, {len(pooled)} ordinary rows without a province accounted for {share(regions["UNKNOWN"],total(reviewed))} of the reported amount.',
        'Sum reviewed ordinary amounts coded UNKNOWN and divide by the full national sum. All these rows carry grouped labels. Keep the separate NA code out of the numerator.',
        'Roughly what share of reviewed 2023 ordinary federal party contribution dollars sat in rows with a blank province?',
        ['1%', '8%', '21%', '52%'], 2,
        [('Blank province',money(regions['UNKNOWN'])), ('All regions and codes',money(total(reviewed))), ('Share',share(regions['UNKNOWN'],total(reviewed)))], '#regions')
    add('review', 'How much did review change the national figure?',
        f'Canada’s reviewed 2023 federal party returns show {money(diff)} more in ordinary contributions than the submitted versions.',
        'Subtract the submitted ordinary total from the reviewed ordinary total across all regions. These versions cover the same year. The difference alone cannot identify individual corrections.',
        'How did Canada’s ordinary contribution total change between submitted and reviewed 2023 federal party returns?',
        ['Up about $42,000', 'Down about $42,000', 'Up about $420,000', 'It stayed the same'], 0,
        [('Submitted',money(total(submitted))), ('Reviewed',money(total(reviewed))), ('Increase',money(diff))], '#review')
    add('amounts', 'How often does a row show less than $100?',
        f'Amounts below $100 appeared on {share(small,count(reviewed))} of ordinary rows in Canada’s reviewed 2023 federal party returns.',
        'Add the first two amount bands and divide by all reviewed ordinary rows. A grouped row counts once at its displayed amount. This cannot measure the percentage of donors giving less than $100.',
        'About what share of reviewed ordinary rows in Canada’s 2023 federal party returns showed less than $100?',
        ['One in ten', 'One in four', 'One in two', 'Two in three'], 3,
        [('Below $100',f'{small:,} rows'), ('All displayed amounts',f'{count(reviewed):,} rows'), ('Share of rows',share(small,count(reviewed)))], '#amounts')
    add('parties', 'One party accounted for over half',
        f'The Conservative Party of Canada accounted for {share(first[1],total(reviewed))} of reviewed ordinary federal party contribution dollars in 2023.',
        'Group reviewed ordinary amounts by recipient party, including rows without a province. Divide the largest party total by the sum across all parties. Other revenue falls outside this comparison.',
        'Which federal party accounted for over half of reviewed ordinary contribution dollars in Canada in 2023?',
        ['Liberal Party of Canada', 'New Democratic Party', first[0], 'Green Party of Canada'], 2,
        [(first[0],money(first[1])), (second[0],money(second[1])), ('All parties',money(total(reviewed)))], '#parties')
    add('west', 'How close were B.C. and Alberta?',
        f'In reviewed 2023 returns, federal parties reported {money(regions["BC"]-regions["AB"])} more in ordinary contributions from B.C. than from Alberta.',
        'Group reviewed ordinary rows by contributor province and subtract Alberta from British Columbia. Leave unassigned amounts outside both totals. These are reported locations, so the comparison does not measure where parties spent the money.',
        'In the reviewed 2023 returns, how much more did federal parties report in ordinary contributions from B.C. than from Alberta?',
        ['$75,000', '$750,000', '$7.5 million', '$15 million'], 1,
        [('British Columbia',money(regions['BC'])), ('Alberta',money(regions['AB'])), ('Difference',money(regions['BC']-regions['AB']))], '#regions')
    add('directed', 'A separate stream for leadership contestants',
        f'Canada’s reviewed 2023 federal party returns list {count(directed):,} directed contribution rows totalling {money(total(directed))}.',
        'Select reviewed records marked directed to leadership contestants. Sum their amounts and row counts separately from ordinary party contributions. A contributor may appear more than once.',
        'About how much did directed contributions total in reviewed Canadian federal party returns for 2023?',
        ['$515,000', '$51,500', '$5.15 million', '$51.5 million'], 0,
        [('Directed rows',f'{count(directed):,}'), ('Directed amount',money(total(directed))), ('Ordinary amount, excluded',money(total(reviewed)))], '#directed')
    return cards


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    rendered = json.dumps(mine(args.checkout), indent=2, ensure_ascii=False)+'\n'
    if args.check:
        if OUT.read_text(encoding='utf8') != rendered:
            raise SystemExit('Saved facts differ from the pinned edition')
    else:
        OUT.write_text(rendered, encoding='utf8')
