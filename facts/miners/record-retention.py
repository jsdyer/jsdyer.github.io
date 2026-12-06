"""Check five reviewed retention rules against a dated Government Memory Map export."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REV = 'aea171f9b8e03d18c573bbef7732ec700600c8b3'
FILE = 'data/official-export.json.gz'
URL = f'https://raw.githubusercontent.com/jsdyer/governmentmemory/{REV}/{FILE}'
OUTPUT = ROOT / 'data/record-retention.json'
DIGEST = '7a9de1fa32bb209a665855341d7d586f2963acc465446a180e02e267c6c945a2'

# Each interpretation is tied to this edition. Review exceptions before updating.
CASES = [
    ('IRCC PPU 081', 'passport', 'Does your passport application outlast your passport?',
     'Canada generally keeps passport applications and supporting documents until the applicant turns 100. Microfilmed applications have a separate 75-year rule.',
     'IRCC uses the applicant’s age for the general rule. If a valid passport expires after the holder turns 100, IRCC keeps the electronic application and supporting documents for another term equal to the passport’s validity period. A retention rule cannot confirm an individual file survives.',
     'What age does IRCC use in its general rule for keeping passport applications?',
     ['65', '80', '100', '110'], 2,
     [('General rule', 'Until age 100'), ('Microfilmed applications', '75 years'), ('Passport valid past age 100', 'Extra electronic retention period')]),
    ('CRA PPU 242', 'calls', 'How long might CRA keep a recording of your call?',
     'CRA lists 60 days for call recordings held for evaluation. It can keep recordings actually used for evaluation for up to three years.',
     'The contact centre entry separates calls held for possible review from calls used to evaluate quality or performance. It also gives a different rule for authenticated chats. These periods do not tell you whether CRA recorded a particular call.',
     'How long does CRA say it keeps authenticated contact centre chat transcripts?',
     ['60 days', 'One year', 'Two years', 'Ten years'], 2,
     [('Calls held for evaluation', '60 days'), ('Calls used for evaluation', 'Up to three years'), ('Authenticated chats', 'Two years')]),
    ('CRA PPU 718', 'access', 'Does CRA keep records about employees opening tax files?',
     'CRA tracks employee access to taxpayer information. Its published rule keeps these monitoring records for the current fiscal year and four more years.',
     'CRA describes checking whether employees needed the information for their work. This entry concerns those checks. It cannot establish who opened a particular account or which details CRA could release.',
     'After the current fiscal year, how many more years does CRA keep these monitoring records?',
     ['One', 'Four', 'Seven', 'Ten'], 1,
     [('Activity', 'Monitoring employee access to taxpayer information'), ('Retention', 'Current fiscal year plus four years')]),
    ('IRCC PPU 067', 'card', 'Can a permanent resident card photo outlast the paper file?',
     'IRCC lists indefinite retention for a permanent resident card photo. Its Sydney office destroys the paper records two years after the last administrative action.',
     'The permanent resident card entry gives different rules for paper records in Sydney, electronic details and the image bank. IRCC describes keeping the image for compliance and enforcement. Indefinite means the rule sets no fixed end date.',
     'Which permanent resident card item does IRCC say it keeps indefinitely in an image bank?',
     ['A photograph', 'A postage receipt', 'A fee invoice', 'A return envelope'], 0,
     [('Paper records in Sydney', 'Two years after the last administrative action'), ('Photograph in the image bank', 'Indefinitely')]),
    ('SSC PCU 906', 'network', 'When does the clock start on federal network monitoring records?',
     'Shared Services Canada measures its one-year retention period for personal information in its network monitoring bank from the last administrative action.',
     'The inventory describes possible log details such as IP addresses and sites visited. The last administrative action can occur after the visit. This entry covers networks that Shared Services Canada oversees. Other operators can have different rules.',
     'What starts the one-year period in the Shared Services Canada network monitoring entry?',
     ['A website visit', 'The next January 1', 'The last administrative action', 'A password change'], 2,
     [('Possible log detail', 'IP address'), ('Personal information retention', 'One year after the last administrative action')]),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = (args.checkout / FILE).read_bytes() if args.checkout else urlopen(URL, timeout=60).read()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError('Review the new inventory before changing the edition')
    data = json.loads(gzip.decompress(raw))
    cards = []
    for code, key, title, fact, method, question, choices, answer, evidence in CASES:
        row, = (r for r in data['records'] if r['code'] == code)
        if not row['retention']:
            raise ValueError(code)
        cards.append(dict(id='retention-' + key, topic='Federal record retention', title=title,
                          fact=fact, method=method, question=question, options=choices, answer=choices[answer],
                          record='https://coolcode.ca/governmentmemory/#query=' + quote_plus(code),
                          publisher=row['institution'], source=row['link'],
                          snapshot='Info Source inventories retrieved ' + data['retrievedAt'][:10],
                          input=f'https://github.com/jsdyer/governmentmemory/blob/{REV}/{FILE}',
                          evidence=[dict(label=k, value=v) for k, v in [('Inventory code', code), *evidence]]))
    text = json.dumps(cards, ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if OUTPUT.read_text() != text:
            raise SystemExit('Retention cards differ from the reviewed edition')
    else:
        OUTPUT.write_text(text)


if __name__ == '__main__':
    main()
