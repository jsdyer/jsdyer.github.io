"""Verify the physical pages against the original Nova Scotia disclosure using Poppler."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

from _record_cards import collection

PDF = 'https://coolcode.ca/evidencelab/2020-00906-TIR_PublicPackage.pdf'
HASH = 'a65e8c534e46c7d963d68be6b119225a74ce331114b2f05ced0b6a508b10f2a1'


def mine(raw):
    if hashlib.sha256(raw).hexdigest() != HASH:
        raise ValueError('Review changed disclosure')
    pages = subprocess.check_output(['pdftotext','-layout','-l','20','-','-'],input=raw).decode().split('\f')
    for page,key,level,day in [(19,'ANT068',1,'2019-07-26'),(20,'ANT068',2,'2015-12-08'),
                               (3,'ANN026',1,'2020-04-20'),(3,'ANN026',2,'2017-09-13')]:
        lines = [' '.join(line.split()) for line in pages[page-1].splitlines()]
        assert any(line.startswith(key+' ') and f'Level {level} {day}' in line for line in lines)
    cards, add = collection('pdf-evidence','Nova Scotia inspection documents','Province of Nova Scotia',
                            'https://openinformation.novascotia.ca/d/8psg-54u5','Release 2020-00906-TIR')
    add('south','evidencelab/?example=south#example','One bridge across two pages',
        'In Nova Scotia’s 2020 bridge disclosure, the MacDonald Bridge at South River has inspection rows on consecutive PDF pages, 19 and 20.',
        'Match structure ANT068 across the page break. Count physical PDF pages including the cover. This bridge is distinct from the Halifax Harbour crossing.',
        'Which structure number connects the two South River inspection rows?',
        'ANT068',['ANN026','ANN001','ANT086'],[('Page 19','Level 1 · July 26, 2019'),('Page 20','Level 2 · December 8, 2015')])
    days = (date(2020,4,20)-date(2017,9,13)).days
    add('tidal','evidencelab/?example=tidal#example','Two dates at the Annapolis Tidal Gate',
        f'The two inspection dates listed for the Annapolis Tidal Gate Bridge on page 3 of Nova Scotia’s 2020 disclosure are {days} days apart.',
        'Subtract the Level 2 date from the Level 1 date for ANN026. The gap compares these two rows. Other inspections may exist.',
        'How far apart are the two dates listed for ANN026 on PDF page 3?',f'{days} days',
        ['95 days','365 days','730 days'],[('Level 2','September 13, 2017'),('Level 1','April 20, 2020')])
    for i,(row,first) in enumerate(zip(cards,[19,3])):
        row['input'] = PDF
        row['options'].insert(i+1,row['options'].pop(0))
        for j,item in enumerate(row['evidence']):
            item['url'] = PDF+'#page='+str(first+(j if i==0 else 0))
    return cards


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf',type=Path)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    raw = args.pdf.read_bytes() if args.pdf else urlopen(PDF,timeout=60).read()
    text = json.dumps(mine(raw),indent=2,ensure_ascii=False)+'\n'
    path = Path(__file__).resolve().parents[1]/'data/pdf-evidence.json'
    if args.check:
        if path.read_text()!=text:
            raise SystemExit('Review changed findings')
    else:
        path.write_text(text)
