"""Reproduce Mushroom Calendar discoveries from a pinned iNaturalist capture."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

REV = 'f1d1071587ee8b6e5583a988514146e6a4f7b47a'
FILE = 'data/current.json'
INPUT = f'https://raw.githubusercontent.com/jsdyer/mushroomcalendar/{REV}/{FILE}'
SHA = '993e40a47746b340caf51408bed8f59a2f8c93ed3cc90ac851d3c453878013d0'
DEST = Path(__file__).resolve().parents[1] / 'data/fungi.json'
BASE = 'https://coolcode.ca/mushroomcalendar/'


def mine(data):
    sources = {q['area']: q['url'] + '&quality_grade=research&captive=false' for q in data['queries']}
    records = {a: [r for r in data['records'] if r['area'] == a and r['quality'] == 'research'
                   and not r['captive']] for a in sources}
    months = {a: Counter(r['month'] for r in rows) for a, rows in records.items()}
    facts = []

    def add(area, key, title, fact, method, question, answer, others, evidence, record=None):
        choices = sorted([answer, *others], key=lambda s: sha256((key + s).encode()).digest())
        scope = ('Use Mushroom Calendar’s study rectangle and its CC0, CC BY and CC BY-NC iNaturalist '
                 'fungi records from 2023–2025. Keep research-grade observations outside the captive or '
                 'cultivated category. Count observations by date observed, including repeat sightings. '
                 'Reporting effort affects counts, so these are not population estimates. ')
        facts.append(dict(id='fungi-' + key, topic='Fungi observations', title=title, fact=fact,
                          method=scope + method, question=question, options=choices, answer=answer,
                          record=BASE + (record or f'regions/{area}/'), source=sources[area],
                          publisher='iNaturalist observations (API)', input=INPUT,
                          snapshot=f"Mushroom Calendar · {data['captured_at'][:10]} UTC. The saved records include contributor names, observation IDs and licences. Live identifications and counts can change.",
                          evidence=[dict(label=k, value=v, url=BASE + link) for k, v, link in evidence]))

    oct_, nov = months['langley'][10], months['langley'][11]
    n = len(records['langley'])
    assert oct_ + nov > n / 2
    add('langley', 'langley-autumn', 'Two months outweigh the other ten',
        f'October and November account for {oct_+nov:,} of {n:,} wild research-grade fungi observations in Mushroom Calendar’s 2023–25 Langley sample.',
        'Pool the three years. Divide the October and November sum by the count for all months.',
        'Which pair of months accounts for over half the Langley fungi observations in Mushroom Calendar’s 2023–25 research-grade wild sample?',
        'October and November', ['April and May', 'July and August', 'November and December'],
        [('October', str(oct_), '?area=langley&month=10'), ('November', str(nov), '?area=langley&month=11'),
         ('Share of all months', f'{(oct_+nov)/n:.1%}', 'regions/langley/')])

    days = Counter(r['date'] for r in records['halifax'] if r['month'] == 9)
    (a, first), (b, second), (_, third) = days.most_common(3)
    assert (a, b) == ('2023-09-29', '2024-09-27') and second > third
    total = sum(days.values())
    add('halifax', 'halifax-september', 'Two busy Fridays in Halifax',
        f'Two Fridays account for {first+second} of {total} September wild research-grade fungi observations in Mushroom Calendar’s Halifax sample for 2023–25.',
        'Filter September and group by full observation date. Add the two largest daily counts. September 29, 2023 and September 27, 2024 both fell on a Friday.',
        'Roughly what share of Mushroom Calendar’s 2023–25 Halifax September wild research-grade fungi records fell on its two busiest dates?',
        f'{(first+second)/total:.0%}', ['5%', '16%', '82%'],
        [(a, str(first), '?area=halifax&month=9'), (b, str(second), '?area=halifax&month=9'),
         ('All Septembers', str(total), 'regions/halifax/')], '?area=halifax&month=9')

    m = months['london']
    assert m[4] > m[9] + m[10]
    add('london', 'london-april', 'A spring peak in southwestern Ontario',
        f'Around London, Ontario, April alone beat September and October combined ({m[4]} to {m[9]+m[10]}) in Mushroom Calendar’s 2023–25 wild research-grade fungi sample.',
        'Sum each calendar month across years. Compare April with the sum of September and October.',
        'Which month beat September and October combined for wild research-grade fungi records around London, Ontario, in Mushroom Calendar’s 2023–25 sample?',
        'April', ['May', 'July', 'August'],
        [(label, str(m[i]), f'?area=london&month={i}') for i, label in [(4, 'April'), (9, 'September'), (10, 'October')]])

    m = months['winnipeg']
    assert m[1] > m[7]
    add('winnipeg', 'winnipeg-january', 'Fungi sightings in the Winnipeg winter',
        f'Winnipeg’s January count beat July by {m[1]-m[7]} observations ({m[1]} to {m[7]}) in Mushroom Calendar’s 2023–25 wild research-grade fungi sample.',
        'Add the three January counts and subtract the three July counts. Fungi include lichens and persistent growths that can be seen in winter.',
        'Which pair gives Winnipeg’s January and July counts, in that order, in the 2023–25 wild research-grade Mushroom Calendar sample?',
        f'{m[1]} and {m[7]}', ['21 and 30', '0 and 30', '14 and 44'],
        [('January', str(m[1]), '?area=winnipeg&month=1'), ('July', str(m[7]), '?area=winnipeg&month=7')])

    totals = {}
    for area in ('edmonton', 'winnipeg'):
        counts = Counter(r['name'] for r in records[area])
        (name, count), (_, second) = counts.most_common(2)
        assert name == 'Apiosporina morbosa' and count > second
        totals[area] = count
    add('edmonton', 'black-knot', 'The same fungus tops two Prairie lists',
        f'Black knot led both Edmonton ({totals["edmonton"]}) and Winnipeg ({totals["winnipeg"]}) by observation count in Mushroom Calendar’s 2023–25 wild research-grade fungi samples.',
        'Rank scientific names separately in each rectangle. The top name in both is Apiosporina morbosa, also called black knot. See the top taxa with all months selected.',
        'Which fungus tops both Edmonton and Winnipeg by observation count in Mushroom Calendar’s 2023–25 wild research-grade samples?',
        'Black knot', ['Shaggy mane', 'Turkey-tail', 'Oakmoss'],
        [(a.title(), f'{count} black knot records', '?area=' + a) for a, count in totals.items()],
        '?area=edmonton&compare=winnipeg')
    facts[-1]['evidence'].append(dict(label='Winnipeg source query', value='iNaturalist API', url=sources['winnipeg']))
    return facts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = (subprocess.check_output(['git', '-C', args.checkout, 'show', f'{REV}:{FILE}'])
            if args.checkout else urlopen(INPUT, timeout=90).read())
    if sha256(data).hexdigest() != SHA:
        raise SystemExit('Unexpected Mushroom Calendar input')
    text = json.dumps(mine(json.loads(data)), ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if DEST.read_text(encoding='utf-8') != text:
            raise SystemExit('Fungi findings differ from the pinned edition')
    else:
        DEST.write_text(text, encoding='utf-8')
