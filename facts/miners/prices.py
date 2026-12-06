"""Mine one reference month of Statistics Canada table 18-10-0245-01.

python3 facts/miners/prices.py --check             # reproduce the edition offline
python3 facts/miners/prices.py --verify-source     # check the dated cells against StatCan
python3 facts/miners/prices.py                     # regenerate facts/data/prices.json

--source-zip FILE substitutes a downloaded 18100245-eng.zip for the online source.
The reviewed CSV preserves all source rows for the month, including suppressed cells,
and its SHA-256 is pinned below. Average retail prices are used for cross-sectional
comparisons within one month, consistent with Statistics Canada's methodological guide.
"""
import argparse
import csv
import hashlib
import io
import json
import random
import re
import zipfile
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
HASH = '899347823490daa549927462541ac3a6c3f33c2654c050d3bc96c96ace6a5221'
MONTH, PERIOD = '2026-10', 'October 2026'
# Show twelve calendar months of context, keeping the cited month selected.
_year, _month = map(int, MONTH.split('-'))
HISTORY_START = f'{_year - int(_month < 12)}-{_month % 12 + 1:02d}'
FILE = f'prices-{MONTH}-{HASH[:12]}.csv'
SNAPSHOT = ROOT / 'inputs' / FILE
OUT = ROOT / 'data' / 'prices.json'
BASE = 'https://coolcode.ca/priceatlas/'
CSV_URL = 'https://www150.statcan.gc.ca/n1/tbl/csv/18100245-eng.zip'
API = 'https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange?'
NAMES = dict(CA='Canada', BC='British Columbia', AB='Alberta', SK='Saskatchewan',
             MB='Manitoba', ON='Ontario', QC='Quebec', NB='New Brunswick',
             NS='Nova Scotia', PE='Prince Edward Island', NL='Newfoundland and Labrador',
             YT='Whitehorse', NT='Yellowknife')
PROVINCES = tuple(k for k in NAMES if k not in ('CA', 'YT', 'NT'))
D = Decimal
CENT = D('0.01')


def cash(value):
    return f'${value.quantize(CENT, rounding=ROUND_HALF_UP):,.2f}'


def percent(value):
    return f'{(value * 100).quantize(D("0.1"), rounding=ROUND_HALF_UP):,.1f}%'


def package_label(name):
    food, separator, quantity = name.partition(', ')
    return f'{food} ({quantity})' if separator else name


def extract(raw):
    """Preserve the source's monthly cells and precision. Pin row/column order."""
    fields = ['REF_DATE', 'GEO', 'Products', 'VECTOR', 'VALUE', 'STATUS']
    output = io.StringIO()
    writer = csv.DictWriter(output, fields, extrasaction='ignore', lineterminator='\n')
    writer.writeheader()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, z.open('18100245.csv') as stream:
        rows = [row for row in csv.DictReader(io.TextIOWrapper(stream, encoding='utf-8-sig')) if row['REF_DATE'] == MONTH]
    for row in sorted(rows, key=lambda x: (x['Products'], x['GEO'])):
        if row['UOM'] != 'Dollars' or row['SCALAR_FACTOR'] != 'units':
            raise ValueError('Unexpected source unit')
        writer.writerow(row)
    return output.getvalue().encode()


def read_items():
    if hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest() != HASH:
        raise ValueError('Reviewed price edition hash differs')
    codes = {name: code for code, name in NAMES.items()}
    codes.update({'Whitehorse, Yukon': 'YT', 'Yellowknife, Northwest Territories': 'NT'})
    items = defaultdict(dict)
    with SNAPSHOT.open(newline='', encoding='utf-8') as file:
        for row in csv.DictReader(file):
            name, area, vector = row['Products'].strip(), codes[row['GEO']], row['VECTOR']
            assert row['REF_DATE'] == MONTH and re.fullmatch(r'v\d+', vector) and area not in items[name]
            if row['VALUE'] and row['STATUS'] not in ('x', 'F', '..', '...'):
                items[name][area] = (D(row['VALUE']), vector)
    return items


class Edition:
    def __init__(self):
        self.items = read_items()
        self.facts = []

    def price(self, name, area):
        return self.items[name][area][0]

    def chart(self, name, areas):
        return BASE + '?' + urlencode(dict(product=self.items[name]['CA'][1], areas=','.join(areas),
                                           unit='package', **{'from': HISTORY_START, 'through': MONTH, 'month': MONTH})) + '#plot'

    def receipt(self, names, a, b):
        return BASE + 'receipt-time-machine/?' + urlencode(dict(left=a, right=b, month=MONTH,
            basket=','.join(self.items[name]['CA'][1] + ':1' for name in names)))

    def source(self, cells):
        vectors = sorted({self.items[name][area][1][1:] for name, area in cells})
        return API + urlencode(dict(vectorIds=','.join(vectors), startRefPeriod=MONTH+'-01',
                                    endReferencePeriod=MONTH+'-01'))

    def evidence(self, name, area):
        return dict(label=NAMES[area], value=cash(self.price(name, area)), url=self.chart(name, [area]))

    def add(self, key, title, fact, method, question, choices, answer, record, cells, evidence):
        key = 'prices-' + key + '-2026-10'
        choices = list(choices)
        if len(set(choices)) != 4 or choices.count(answer) != 1:
            raise ValueError(f'Ambiguous choices for {key}')
        random.Random(key).shuffle(choices)
        self.facts.append(dict(id=key, topic='Grocery prices', title=title, fact=fact, method=method,
            question=question, options=choices, answer=answer, record=record, source=self.source(cells),
            publisher='Statistics Canada', evidence=evidence,
            snapshot='October 2026 · CAD · Table 18-10-0245-01 · released December 2, 2026',
            input='https://coolcode.ca/facts/inputs/' + FILE))


# Each label describes the exact published quantity.
GOODS = {
    'potatoes': ('Potatoes, 4.54 kilograms', 'a 4.54 kg bag of potatoes'),
    'eggs': ('Eggs, 1 dozen', 'a dozen eggs'),
    'milk': ('Milk, 1 litre', 'one litre of milk'),
    'salmon': ('Salmon, per kilogram', 'a kilogram of salmon'),
    'rice': ('White rice, 2 kilograms', '2 kg of white rice'),
    'carrots': ('Carrots, 1.36 kilograms', '1.36 kg of carrots'),
    'broccoli': ('Broccoli, unit', 'one unit of broccoli'),
    'pasta-sauce': ('Pasta sauce, 650 millilitres', '650 mL of pasta sauce'),
    'oranges': ('Oranges, 1.36 kilograms', '1.36 kg of oranges'),
    'beef-ribs': ('Beef rib cuts, per kilogram', 'a kilogram of beef rib cuts'),
    'bananas': ('Bananas, per kilogram', 'a kilogram of bananas'),
    'pork-shoulder': ('Pork shoulder cuts, per kilogram', 'a kilogram of pork shoulder cuts'),
}


def only_winner(ranked):
    """A superlative needs a unique winner even at the precision actually shown."""
    if ranked[0][0] == ranked[1][0]:
        raise ValueError(f'Tied first place: {ranked[:2]}')
    return ranked[0]


def squeeze_options(ranking):
    return [ranking[i][1] for i in (0, 1, len(ranking)//2, -1)]


def provincial_prices(e):
    low_questions = {'rice', 'pasta-sauce', 'beef-ribs', 'oranges', 'potatoes', 'bananas'}
    for key, (name, label) in GOODS.items():
        ranked = sorted((e.price(name, g), g) for g in PROVINCES)
        low, high = only_winner(ranked), only_winner(ranked[::-1])
        gap = high[0] - low[0]
        direction = 'lowest' if key in low_questions else 'highest'
        order = ranked if direction == 'lowest' else ranked[::-1]
        codes = squeeze_options(order)
        e.add(f'{key}-range', f'{label[0].upper()+label[1:]} spanned a {cash(gap)} provincial price gap',
              f'Across the ten provinces in {PERIOD}, the monthly average for {label} ranged from '
              f'{cash(low[0])} in {NAMES[low[1]]} to {cash(high[0])} in {NAMES[high[1]]}.',
              f'Rank the ten provincial averages for “{name}” in the same reference month. '
              'Subtract the lowest from the highest. Canada and the two northern cities are separate geographies.',
              f'Which province had the {direction} published average for {label} in {PERIOD}?',
              [NAMES[g] for g in codes], NAMES[order[0][1]], e.chart(name, PROVINCES),
              [(name, g) for g in PROVINCES], [e.evidence(name, g) for g in codes])


GROUPS = {
    'fruit': ('fruit prices', ['Apples, per kilogram','Bananas, per kilogram','Grapes, per kilogram','Pears, per kilogram']),
    'beef': ('beef cuts', ['Beef rib cuts, per kilogram','Beef striploin cuts, per kilogram','Beef top sirloin cuts, per kilogram','Ground beef, per kilogram']),
    'tinned': ('canned foods', ['Canned soup, 284 millilitres','Canned tuna, 170 grams','Canned corn, 341 millilitres','Canned tomatoes, 796 millilitres']),
    'freezer': ('frozen foods', ['Frozen peas, 750 grams','Frozen french fried potatoes, 750 grams','Frozen broccoli, 500 grams','Frozen green beans, 750 grams']),
    'dairy': ('dairy products', ['Butter, 454 grams','Block cheese, 500 grams','Cream, 1 litre','Yogurt, 500 grams']),
    'oils': ('pantry items', ['Vegetable oil, 3 litres','Olive oil, 1 litre','Ketchup, 1 litre','Peanut butter, 1 kilogram']),
    'chicken': ('chicken products', ['Chicken breasts, per kilogram','Chicken drumsticks, per kilogram','Chicken thigh, per kilogram','Whole chicken, per kilogram']),
    'breakfast': ('breakfast items', ['Cereal, 400 grams','White bread, 675 grams','Eggs, 1 dozen','Apple juice, 2 litres']),
}


def item_spreads(e):
    for key, (group, names) in GROUPS.items():
        ranges = {}
        for name in names:
            values = sorted((e.price(name, g), g) for g in PROVINCES)
            ranges[name] = (values[0][0], values[-1][0])
        ranked = sorted(((hi / lo - 1, name) for name, (lo, hi) in ranges.items()), reverse=True)
        ratio, winner = only_winner(ranked)
        assert percent(ratio) != percent(ranked[1][0])
        low, high = ranges[winner]
        evidence = [dict(label=name, value=f'{cash(lo)} to {cash(hi)} · {percent(hi/lo-1)} spread',
                         url=e.chart(name, PROVINCES)) for name, (lo, hi) in ranges.items()]
        e.add(key+'-spread', f'{winner.split(",")[0]} had the widest relative spread of four {group}',
              f'In {PERIOD}, the ten provincial averages for {package_label(winner).lower()} ran from {cash(low)} to '
              f'{cash(high)}. The high was {percent(ratio)} above the low, the widest relative gap among the four {group} compared.',
              'For each listed package, divide its highest provincial price by its lowest provincial price and subtract one. '
              'Rank those four spreads using unrounded values. All ten provinces reported each product.',
              f'Which of these four {group} had the widest percentage gap between its lowest and highest provincial averages in {PERIOD}?',
              names, winner, e.chart(winner, PROVINCES), [(n, g) for n in names for g in PROVINCES], evidence)


PACKS = [
    ('milk', 'Milk, 4 litres', 'Milk, 1 litre', '4 L milk', '1 L milk', D(4), 'L'),
    ('onions', 'Onions, 1.36 kilograms', 'Onions, per kilogram', '1.36 kg onion bag', 'loose onions', D('1.36'), 'kg'),
    ('oranges', 'Oranges, 1.36 kilograms', 'Oranges, per kilogram', '1.36 kg orange bag', 'loose oranges', D('1.36'), 'kg'),
    ('potatoes', 'Potatoes, 4.54 kilograms', 'Potatoes, per kilogram', '4.54 kg potato bag', 'loose potatoes', D('4.54'), 'kg'),
]


def pack_comparisons(e):
    for key, big, small, big_label, small_label, qty, unit in PACKS:
        areas = [g for g in PROVINCES if g in e.items[big] and g in e.items[small]]
        ranked = sorted(((e.price(small,g) - e.price(big,g)/qty, g) for g in areas), reverse=True)
        delta, best = only_winner(ranked)
        opts = squeeze_options(ranked)
        absent = [NAMES[g] for g in PROVINCES if g not in areas]
        cover = f'Both series cover {len(areas)} provinces' + (f', excluding {", ".join(absent)}' if absent else '') + '.'
        e.add(key+'-pack', f'{NAMES[best]} had the largest per-{unit} gap between {big_label} and {small_label}',
              f'In {PERIOD} in {NAMES[best]}, {big_label} averaged {cash(e.price(big,best))} '
              f'({cash(e.price(big,best)/qty)}/{unit}), versus {cash(e.price(small,best))}/{unit} for {small_label}. '
              f'The {cash(delta)}/{unit} difference was the largest saving for the larger format among the {len(areas)} provinces with both prices.',
              f'Divide the larger package price by {qty} and subtract that unit price from the smaller-format price per {unit}. '
              + cover + ' These are separately published product averages.',
              f'Where was the biggest per-{unit} saving for {big_label} compared with {small_label} in {PERIOD}, among provinces with both prices?',
              [NAMES[g] for g in opts], NAMES[best], e.receipt([big,small],best,ranked[1][1]),
              [(n,g) for n in (big,small) for g in areas],
              [dict(label=NAMES[g], value=f'{cash(e.price(big,g))} ÷ {qty} vs. {cash(e.price(small,g))}/{unit} · {cash(delta2)}/{unit} gap',
                    url=e.receipt([big,small],g,'CA')) for delta2,g in ranked if g in opts])


BASKETS = [
    ('breakfast','breakfast',['Eggs, 1 dozen','Milk, 2 litres','White bread, 675 grams','Butter, 454 grams'],'BC','NS'),
    ('baking','baking',['Wheat flour, 2.5 kilograms','White sugar, 2 kilograms','Butter, 454 grams','Eggs, 1 dozen'],'AB','QC'),
    ('produce','produce',['Apples, per kilogram','Carrots, 1.36 kilograms','Potatoes, 4.54 kilograms','Onions, 1.36 kilograms'],'ON','MB'),
    ('coffee','break-room',['Roasted or ground coffee, 340 grams','Tea (20 bags)','Cream, 1 litre','White sugar, 2 kilograms'],'NB','SK'),
    ('pasta','pasta-night',['Dry or fresh pasta, 500 grams','Pasta sauce, 650 millilitres','Ground beef, per kilogram','Block cheese, 500 grams'],'NL','PE'),
    ('soup','soup-pot',['Dried lentils, 900 grams','Canned tomatoes, 796 millilitres','Carrots, 1.36 kilograms','Onions, 1.36 kilograms'],'AB','NB'),
    ('yellowknife','pantry',['Canola oil, 3 litres','White rice, 2 kilograms','Dried lentils, 900 grams','Peanut butter, 1 kilogram'],'YT','NT'),
    ('salmon','fish-supper',['Salmon, per kilogram','Lemons, unit','Potatoes, 4.54 kilograms','Frozen peas, 750 grams'],'BC','QC'),
    ('north-coffee','breakfast',['Roasted or ground coffee, 340 grams','Cereal, 400 grams','White bread, 675 grams','Peanut butter, 1 kilogram'],'NT','AB'),
]


def basket_drivers(e):
    for key, basket, names, a, b in BASKETS:
        gaps = sorted(((abs(e.price(n,a) - e.price(n,b)), n) for n in names), reverse=True)
        delta, winner = only_winner(gaps)
        total = {g:sum(e.price(n,g) for n in names) for g in (a,b)}
        higher = max((a,b), key=lambda g:e.price(winner,g))
        pair = f'{NAMES[a]} and {NAMES[b]}'
        record = e.receipt(names,a,b)
        method = ('Add one of each listed package (one kilogram for per-kilogram items). Rank the absolute '
                  'differences between corresponding lines. This illustrative receipt adds published average prices.')
        if a == 'NT' or b == 'NT':
            method += ' Northern figures cover the named city.'
        e.add(key+'-receipt', f'{winner.split(",")[0]} explains the largest line difference in a {basket} basket',
              f'In {PERIOD}, a four-item {basket} basket totalled {cash(total[a])} in {NAMES[a]} and {cash(total[b])} in {NAMES[b]}. '
              f'{package_label(winner)} had the largest absolute price gap at {cash(delta)}, with the higher average in {NAMES[higher]}.',
              method,
              f'In the four-item {basket} basket shown by the choices, which item had the largest price difference between {pair} in {PERIOD}?',
              names, winner, record, [(n,g) for n in names for g in (a,b)],
              [dict(label=n, value=f'{NAMES[a]} {cash(e.price(n,a))} · {NAMES[b]} {cash(e.price(n,b))}',
                    url=e.chart(n,[a,b])) for n in names])


def regional_baskets(e):
    for key, basket, names, _, _ in BASKETS[:6]:
        ranked = sorted((sum(e.price(n,g) for n in names),g) for g in PROVINCES)
        low, high = only_winner(ranked), only_winner(ranked[::-1])
        options = squeeze_options(ranked)
        quantities = [package_label(name).lower() for name in names]
        ingredients = ', '.join(quantities[:-1]) + ' and ' + quantities[-1]
        e.add(key+'-basket-range', f'The provincial gap on a four-item {basket} basket was {cash(high[0]-low[0])}',
              f'In {PERIOD}, the lowest provincial total for this {basket} basket was {cash(low[0])} in {NAMES[low[1]]}. '
              f'The same published quantities added to {cash(high[0])} in {NAMES[high[1]]}, the highest of the ten provinces.',
              'Add one published unit of each item in each of ten provinces and rank the ten totals. '
              'The receipt uses ' + ingredients + '.',
              f'Which province had the lowest four-item {basket} basket in {PERIOD}? The items were ' + ingredients + '.',
              [NAMES[g] for g in options],NAMES[low[1]],e.receipt(names,low[1],high[1]),[(n,g) for n in names for g in PROVINCES],
              [dict(label=NAMES[g], value=cash(v),url=e.receipt(names,g,'CA')) for v,g in ranked if g in options])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--verify-source', action='store_true')
    parser.add_argument('--source-zip', type=Path)
    args = parser.parse_args()
    if args.verify_source or args.source_zip:
        if args.source_zip:
            raw = args.source_zip.read_bytes()
        else:
            request = Request(CSV_URL, headers={'User-Agent':'CoolCode Canadian Price Atlas build (https://coolcode.ca/priceatlas/)'})
            with urlopen(request, timeout=60) as response:
                raw = response.read()
        if extract(raw) != SNAPSHOT.read_bytes():
            raise ValueError('Published source differs from the pinned edition')
    e = Edition()
    for mine in (provincial_prices,item_spreads,pack_comparisons,basket_drivers,regional_baskets):
        mine(e)
    result = json.dumps(e.facts, ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if result != OUT.read_text(encoding='utf-8'):
            raise ValueError('Regenerated price facts differ')
    else:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(result, encoding='utf-8')
    print(f'{len(e.facts)} price facts from {len(e.items)} published product categories.')


if __name__ == '__main__':
    main()
