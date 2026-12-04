"""Count overlapping material flags on the same directory entry."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    rows = json.loads(raw)['rows']
    cards, add = collection('recycling', 'Recycling drop-offs', 'Divert NS', 'https://divertns.ca/find-depot',
                            'Directory checked December 3, 2026')
    def counts(group, a, b):
        return (sum(a in r['materials'] for r in group), sum(b in r['materials'] for r in group),
                sum({a,b} <= set(r['materials']) for r in group))
    ns = [r for r in rows if r['source'] == 'nova-scotia']
    assert counts(ns,'Electronics','Used paint') == (47,65,44)
    method = 'Count listings that explicitly name both materials. Several listings may share a site. Confirm accepted items and hours with the depot.'
    add('paint', 'depotfinder/results/nova-scotia-electronics-and-paint/', 'Two items in one trip',
        'Of 47 Nova Scotia depot listings that accepted electronics, 44 also listed used paint in the December 3, 2026 directory.',
        method, 'How many of those 47 Nova Scotia electronics listings also included used paint?',
        44, ['12','29','47'], [('Electronics',47), ('Used paint',65), ('Both',44)])
    win = [r for r in rows if r['source'] == 'manitoba' and r['place'] == 'Winnipeg']
    assert counts(win,'Rechargeable batteries','Electronics') == (46,25,8)
    add('batteries', 'depotfinder/results/winnipeg-batteries-and-electronics/', 'Rechargeable batteries in Winnipeg',
        'In the December 3, 2026 Manitoba directory, eight Winnipeg listings accepted both rechargeable batteries and electronics.',
        method, 'How many Winnipeg listings named both rechargeable batteries and electronics?',
        8, ['25','46','71'], [('Rechargeable batteries',46), ('Electronics',25), ('Both',8)])
    cards[-1].update(publisher='Government of Manitoba', source='https://geoportal.gov.mb.ca/datasets/manitoba::recycling-depot-locations/about')
    return cards


if __name__ == "__main__":
    generate("recycling", "depotfinder", "022cccf1b31e4e584816ece2d8cacd2768f62054",
             "web/data/depots.json", "a18823d4cb105e703e36317a2d79816b33f6d627574d3274214deb47437090ce", mine)
