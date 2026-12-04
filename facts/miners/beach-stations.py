"""Keep individual station measurements separate."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    rows = [r for r in json.loads(raw) if r[0] == '2024-07-25' and r[2:4] == ['E. coli','CFU/100 mL']]
    values = {r[1]: int(r[4]) for r in rows}
    assert len(rows) == 5 and sorted(values.values()) == [22,34,38,42,54]
    cards, add = collection('beach-stations', 'Halifax beach sampling', 'Halifax Regional Municipality',
                            'https://www.arcgis.com/home/item.html?id=68567ac8da7f49eea4af051d23ce18d7',
                            'Campbell Point Beach · July 25, 2024')
    add('campbell', 'beachsheet/?beach=halifax-campbell-point-beach&year=2024&date=2024-07-25#scale',
        'Five stations on one beach',
        'On July 25, 2024, five stations at Campbell Point Beach in Halifax recorded E. coli counts ranging from 22 to 54 colony-forming units per 100 mL.',
        'Compare the individual stations from that day. Conditions change. Check current municipal swimming notices before visiting.',
        'How many stations reported E. coli results at Campbell Point Beach on July 25, 2024?',
        len(rows), ['1','2','10'], [(k, f'{v} CFU/100 mL') for k,v in sorted(values.items())])
    return cards


if __name__ == "__main__":
    generate("beach-stations", "beachsheet", "d0942907ce3a0735eb7f0838e49ec1767ed44811",
             "web/data/halifax-campbell-point-beach/2024.json", "9e32b6d827efeaf4321fc861bc249a242942be8ae083acc1ce69273743199df3", mine)
