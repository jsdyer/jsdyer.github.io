"""Reproduce the inputs and verify the 6 December 2026 heritage photos, hearings and tenders edition."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

FACTS = Path(__file__).resolve().parents[1]
SOURCES = {
    'committee-hearings': ('committeereceipt', '1301d416a76a4aa7a5627f54ad4b8341b17d791f', 'web/receipts.json'),
    'heritage-photos': ('forgottenplaces', 'fd9cc2210d695a6c62181f77a56bdc564cc67755', 'scripts/postcards.json'),
    'tender-notices': ('bidwindow', '0a25d5e2fa361ca904f8e207e1b16c586e250516', 'snapshots/open.json.gz'),
}


def extract(topic, checkout):
    repo, revision, path = SOURCES[topic]
    raw = subprocess.check_output(['git', '-C', checkout, 'show', revision + ':' + path])
    data = json.loads(gzip.decompress(raw) if path.endswith('.gz') else raw)
    result = dict(reviewed='2026-12-06', revision='https://github.com/jsdyer/' + repo + '/blob/' + revision + '/' + path,
                  sha256=hashlib.sha256(raw).hexdigest())
    if topic == 'committee-hearings':
        keys = {'ikea-buyback','train-reliability','cruise-shore-power','week-of-email','ten-dollar-internet'}
        result['exchanges'] = [{k:r[k] for k in ('id','hearing','organization','answer','period','transcript')}
                               for r in data['cases'] if r['id'] in keys]
    elif topic == 'heritage-photos':
        result['publisher'] = 'Parks Canada, Canadian Register of Historic Places · Open Government Licence – Canada'
        result['licence'] = 'https://open.canada.ca/en/open-government-licence-canada'
        result['stories'] = [dict(slug=r['slug'], description=r['story'], credit=r['photographer'], photo=r['source'],
                                  register='https://www.historicplaces.ca/en/rep-reg/place-lieu.aspx?id=' + r['id'])
                             for r in data if r['slug'] in {'fort-langley','barkerville','yukon-dredge','pier-21','cape-spear'}]
    else:
        rows = data['notices']
        if len({r['ref'] for r in rows}) != len(rows):
            raise ValueError('Expected one row per CanadaBuys reference')
        result.update(publisher='CanadaBuys · Open Government Licence – Canada',
                      licence='https://open.canada.ca/en/open-government-licence-canada',
                      source=data['source'], csv_sha256=data['csv_sha256'], modified=data['source_modified_at'],
                      time_zone='UTC−05:00 for notice closing times',
                      closing_years=dict(sorted(Counter(r['closed'][:4] for r in rows).items())))
        result['notices'] = [{k:r[k] for k in ('ref','sol','title','buyer','type','delivery','opportunity','published','closed')}
                             for r in rows if r['closed'].startswith(('2100-', '2065-'))
                             or r['sol'] in {'WS5967400952','CSC-2627-0651'}]
    return result


def check(topic, source, cards):
    if len(cards) != 5 or any(c['input'] != 'https://coolcode.ca/facts/inputs/'+topic+'-2026-12-06.json' for c in cards):
        raise ValueError('Review card count and snapshot URLs')
    if topic in ('committee-hearings','heritage-photos'):
        hearing = topic == 'committee-hearings'
        links = {(r['transcript'], 'exchanges/'+r['id']) if hearing else (r['register'], 'postcards/'+r['slug'])
                 for r in source['exchanges' if hearing else 'stories']}
        repo = SOURCES[topic][0]
        if {(c['source'], c['record'].removeprefix('https://coolcode.ca/'+repo+'/').rstrip('/')) for c in cards} != links:
            raise ValueError('Each card must link to its matching original and tool record')
    else:
        totals = source['closing_years']
        century = [r for r in source['notices'] if r['closed'].startswith('2100-')]
        if (sum(totals.values()), totals['2100'], len(century),
            sum(r['type']=='Request for Supply Arrangement' for r in century)) != (976,6,6,3):
            raise ValueError('Review tender totals')
        if next(c for c in cards if c['id']=='tender-century')['answer'] != str(len(century)):
            raise ValueError('Wrong closing-year count')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for repo, _, _ in SOURCES.values():
        parser.add_argument('--'+repo, type=Path, help='Local checkout containing the pinned revision')
    parser.add_argument('--write-inputs', action='store_true', help='Save extracts from supplied repositories')
    parser.add_argument('--check', action='store_true', help='Verify reviewed cards and any supplied repositories')
    args = parser.parse_args()
    for topic, (repo, _, _) in SOURCES.items():
        path = FACTS / 'inputs' / (topic+'-2026-12-06.json')
        checkout = getattr(args, repo)
        if checkout:
            generated = extract(topic, checkout)
            if args.write_inputs:
                path.write_text(json.dumps(generated, ensure_ascii=False, indent=2)+'\n')
            elif generated != json.loads(path.read_text()):
                raise ValueError('Extract differs from pinned '+repo+' records')
        if args.check or not args.write_inputs:
            check(topic, json.loads(path.read_text()), json.loads((FACTS/'data'/(topic+'.json')).read_text()))


if __name__ == '__main__':
    main()
