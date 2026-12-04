"""Read the RIPE NCC case study timeline and address ranges."""
import json
from datetime import datetime
from ipaddress import ip_network
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    d = json.loads(raw)
    cards, add = collection('route-history', 'Internet routing history', 'RIPE NCC', d['source'],
                            'YouTube routing incident · February 24, 2008')
    a,b = [ip_network(r['prefix']) for r in d['routes'][:2]]
    assert b.subnet_of(a) and (a.num_addresses,b.num_addresses) == (1024,256)
    add('block', 'routearchaeologist/youtube-2008/#step-2', 'One quarter of an address range',
        'In the 2008 YouTube routing incident, a competing announcement covered 256 addresses inside a block of 1,024.',
        'Compare the size of the two advertised IPv4 ranges. Networks that accepted both routes could select the more specific match.',
        'How many addresses were in the competing /24 range?', 256, ['128','512','1,024'],
        [(str(a),'1,024 addresses'), (str(b),'256 addresses')])
    start,end = [datetime.strptime(d['events'][i]['time'],'%H:%M') for i in (1,5)]
    minutes = int((end-start).total_seconds()/60)
    assert minutes == 134
    add('clock', 'routearchaeologist/youtube-2008/#step-6', 'The clock on a routing incident',
        'The 2008 YouTube routing case spans about 134 minutes from the unauthorized announcement to the withdrawal recorded in the replay.',
        'Subtract the two UTC times rounded to minutes. Individual viewers could regain access at different times.',
        'How much time separates the two events in the YouTube replay?', '2 hours 14 minutes',
        ['14 minutes','54 minutes','4 hours'], [('Announcement','18:47 UTC'), ('Withdrawal','21:01 UTC')])
    return cards


if __name__ == "__main__":
    generate("route-history", "routearchaeologist", "1a55acf8f40496510055d2cb0cb0cd7962b9a344",
             "web/youtube.json", "500f96c3f5f31b7bb495a0c3ef36918f13b883f115dbf28b91e9fe0ee8471011", mine)
