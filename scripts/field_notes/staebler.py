"""Recreate the two CSVs and a practice catalogue. By Jeffrey Dyer.

Run with Python 3.10+ in an empty folder. No extra packages are needed.
Add --sources to check the two pinned tool models and three RPSC scans.
Hashes identify editions. Check January and March 1892 PDF p. 2 and May–June 1992
PDF p. 25 (printed p. 199) by eye before revising this transcription.

Counts and prices transcribed from L. M. Staebler, The Canadian Philatelist,
January and March 1892 (Royal Philatelic Society of Canada archive). Names are summaries.
The club account is H. S. Dickson's report as reprinted by R. Molar in
“Variations”, The Canadian Philatelist, May–June 1992. No facsimiles included.
"""
import csv
from datetime import date
from hashlib import sha256
import json
import re
import sys
from urllib.request import Request, urlopen

ARCHIVE = 'https://www.rpsc.org/CP_scans/Canadian%20Philatelist%2C%20Vol.%20'
LIST = ARCHIVE + '1.%20No.%206%2C%20January%2C%201892.pdf'
MARCH = ARCHIVE + '1.%20No.%208%2C%20March%2C%201892.pdf'
MEETING = ARCHIVE + '43.%20No.%203%2C%20May-June%2C%201992.%20Whole%20No.%20250.pdf'
RAW = 'https://raw.githubusercontent.com/jsdyer/'
STAMP = RAW + 'stampshelf/926b652610711bf73dfbeead9e5970f79bcd4d6f/web/model.mjs'
CATALOGUE = RAW + 'collectorcatalogue/f879212903b58536467e28cba78fdbb395992134/web/model.mjs'

# Position is the packet number (starting at 1), count precedes cost in cents.
PACKETS = [
    (21,10,'Canada including a postal card'), (20,25,'Canadian revenues'),
    (50,250,'Canada and provincial issues'), (25,25,'U.S. revenues'),
    (50,50,'U.S. revenues'), (30,10,'U.S. postage'), (50,50,'U.S. departments and more'),
    (100,100,'U.S. assortment'), (10,10,'Mexico'), (25,45,'Mexico'),
    (50,100,'Mexico'), (10,12,'Mexican revenues'), (100,12,'Foreign stamps'),
    (100,25,'Foreign postage'), (150,25,'More common foreign stamps'),
    (200,35,'Foreign stamps'), (300,75,'Foreign stamps'), (400,100,'Stamps and catalogue'),
    (100,100,'One per country'), (10,10,'Unused stamps'), (20,50,'Portuguese colonies'),
    (1000,1000,'Large assortment')
]


MARCH_PACKETS = [
    (10,25,'Scarce stamps'), (10,10,'Unused stamps'), (20,12,'Canada including a postal card'),
    (20,25,'Canadian revenues'), (50,250,'Canadian revenues'), (50,500,'Canada and provincial issues'),
    (10,10,'Mexican postage'), (100,12,'Selected foreign stamps'), (100,25,'Foreign stamps'),
    (100,25,'Foreign stamps'), (10,25,'Portuguese colonies'), (50,50,'Spain'),
    (10,25,'Indian states'), (25,25,'U.S. revenues'), (30,10,'U.S. postage'),
    (100,125,'U.S. assortment'), (50,150,'Central America'), (25,30,'South America'),
    (25,25,'British colonies'), (100,150,'Scarce stamps'), (200,55,'Foreign stamps'),
    (1000,1000,'Large assortment')
]


def fetch(url, digest):
    req = Request(url, headers={'User-Agent':'CoolCode.ca philatelic source check (https://coolcode.ca/)'})
    with urlopen(req, timeout=75) as response:
        raw = response.read()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('Check edition of '+url)
    return raw


def check_sources():
    source = fetch(STAMP, 'b49a6f7fac53e3daeb4503dd9aa8fd3d82c0ced13ec477f00df1a4533ec63d43')
    actual = re.findall(rb'\[\s*(\d+),\s*(\d+),\s*(\d+),',source)
    assert [tuple(map(int,a)) for a in actual] == [(i,n,c) for i,(n,c,_) in enumerate(PACKETS,1)]
    fetch(CATALOGUE,'3056de3c6f1b8c33a28f73afebe7790b95b6d8f9853729a3218468edaa55061c')
    fetch(LIST, '95851885afc91ab4fa5d6a6d33315e06d9f543bcf482218ca678bcd2f2b7f144')
    fetch(MARCH, '7c5b28d88b7a4e436074e3c8b9e30d8dc8f2e53e953cedbc6a3665bfb43a3b8f')
    fetch(MEETING, 'a849b0444943dd1eb8b942184e9da330eba2bb882f172a0e42a1cf72c887f66a')
    print('All 22 prices and counts agree with Stamp Shelf. Five editions checked.')


def baskets(first=1, paid=0, count=0, numbers=()):
    if len(numbers)>=3 and 2 in numbers:
        yield paid, count, numbers
    for i in range(first,len(PACKETS)+1):
        size,price,_ = PACKETS[i-1]
        if paid+price<=120:
            yield from baskets(i+1,paid+price,count+size,numbers+(i,))


def main():
    if '--sources' in sys.argv:
        check_sources()
    assert date(1892,12,22).weekday()==3
    assert [i for i,(_,c,_) in enumerate(PACKETS,1) if c%5] == [12,13]
    orders = sorted(baskets())
    assert len({o[2] for o in orders})==len(orders)
    tags = {i:[] for i in range(1,23)}
    for cap,exact,expected,price,high in [
            (100,False,455,97,470),(100,True,15,100,295),
            (120,False,1080,117,521),(120,True,96,120,500)]:
        eligible = [o for o in orders if o[0]==cap or (not exact and o[0]<cap)]
        assert len(eligible)==expected and max(o[1] for o in eligible)==high
        if exact:
            assert all(not {12,13}.intersection(o[2]) for o in eligible)
        winner, = [o for o in eligible if o[1]==high]
        assert winner[0]==price
        for i in winner[2]:
            tags[i].append(f'club{price}')
        print(len(eligible), 'orders', 'exactly' if exact else 'up to', cap, 'cents. Best',winner)

    with open('staebler-orders.csv','w',encoding='utf-8',newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['subtotal_cents','advertised_sum','packet_count','packet_numbers'])
        for cost,qty,ids in orders:
            w.writerow([cost,qty,len(ids),' '.join(map(str,ids))])

    assert len(PACKETS)==len(MARCH_PACKETS)==22
    same = [i for i,(a,b) in enumerate(zip(PACKETS,MARCH_PACKETS),1) if a[:2]==b[:2]]
    assert same==[22]
    entries = []
    with open('staebler-packets.csv','w',encoding='utf-8',newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['edition','packet','advertised_count','price_cents','description','order_tags'])
        for month,stock,url in [('January',PACKETS,LIST),('March',MARCH_PACKETS,MARCH)]:
            for i,(qty,cents,name) in enumerate(stock,1):
                labels = ' '.join(tags[i])
                if month=='March':
                    labels = labels.replace('club','march')
                w.writerow([month,i,qty,cents,name,labels])
                note = 'Practice lot. Quantity is the advertised count. Price covers the packet before postage.'
                if i==2 and month=='January':
                    note += ' Includes 25 and 50 cent Gas Inspection stamps. Condition unspecified.'
                if i==5 and month=='March':
                    note += ' Names Gas Inspection stamps. Denominations unspecified.'
                if i==22:
                    note += (' Bonus to every third buyer.' if month=='January' else ' No chance premium.')
                entries.append(dict(id=f'staebler1892-{month}-{i}',item=f'Packet {i:02} · {name}',
                                    kind='Stamp',year=month+' 1892 ad',qty=str(qty),
                                    cost=f'{cents/100:.2f}',currency='CAD',note=(note+' '+labels).strip(),
                                    link=url+'#page=2'))
    for label,cents,count in [('club97',97,470),('club100',100,295),('club117',117,521),
                              ('club120',120,500),('march100',70,85),('march97',170,150)]:
        selected = [e for e in entries if label in e['note']]
        assert sum(int(e['qty']) for e in selected)==count
        assert sum(int(e['cost'].replace('.','')) for e in selected)==cents
    with open('staebler-shelf.json','w',encoding='utf-8') as f:
        json.dump(dict(version=1,entries=entries),f,ensure_ascii=False,indent=2)
        f.write('\n')


if __name__=='__main__':
    main()
