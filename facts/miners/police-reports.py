"""Read two comparisons from the Nova Scotia police reporting table."""
import gzip
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data = json.loads(gzip.decompress(raw))
    assert data['region'] == 'NS'
    assert any(s['id']=='94' and 'Halifax Metropolitan Area' in s['name'] for s in data['services'])
    assert any(v['id']=='64' and v['name']=='Property crime' for v in data['violations'])
    provincial = data['cells'][data['total']]['64']
    local = data['cells']['94']['64']['2025']
    earlier, later = provincial['1998'], provincial['2025']
    difference = 100 * (local[1] / later[1] - 1)
    decline = 100 * (1 - later[1] / earlier[1])
    assert round(difference)==10 and round(decline)==34
    cards, add = collection('police-reports', 'Nova Scotia police reports', 'Statistics Canada',
        data['source'], data['table'] + ' · released ' + data['released'])
    path = 'violationsheet/#region=NS&service=94&offence=64'
    caveat = 'Police reports depend on reporting practices and boundaries. These rates count recorded incidents per 100,000 people. They cannot measure an individual’s risk.'
    add('halifax', path, 'Halifax and the provincial rate',
        f'In 2025 the Halifax Metropolitan Area municipal police service recorded a property crime rate about {difference:.0f}% above the Nova Scotia rate.',
        'Divide the local rate by the provincial rate, subtract one and convert to a percentage. ' + caveat,
        'How did the 2025 Halifax municipal property crime rate compare with Nova Scotia overall?',
        'About 10% higher', ['About 10% lower', 'About twice as high', 'The rates were identical'],
        [('Halifax municipal incidents', f'{local[0]:,}'), ('Local rate per 100,000',f'{local[1]:,.2f}'),
         ('Provincial rate per 100,000',f'{later[1]:,.2f}')])
    add('province', path, 'Two ends of the provincial series',
        f'Nova Scotia’s police-reported property crime rate was about {decline:.0f}% lower in 2025 than in 1998.',
        'Follow the provincial series. Divide the difference between the two endpoint rates by the 1998 rate. The intervening years can move in either direction. ' + caveat,
        'How did Nova Scotia’s police-reported property crime rate in 2025 compare with 1998?',
        'About a third lower', ['About a third higher','Almost unchanged','About double'],
        [('1998 per 100,000',f'{earlier[1]:,.2f}'), ('2025 per 100,000',f'{later[1]:,.2f}')])
    return cards


if __name__ == "__main__":
    generate("police-reports", "violationsheet", "ff945e0fdba471884660825eb52a715ec3ad1171",
             "web/data/NS.json.gz", "54be591ab9e5680621108d44a5717f3f61ea0bbeabc5da83494665a3b22b003f", mine)
