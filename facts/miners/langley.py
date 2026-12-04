"""Count licence rows at identical published coordinates."""
from collections import Counter
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data=json.loads(raw)
    points=Counter((r['lat'],r['lon']) for r in data['licences'] if None not in (r['lat'],r['lon']))
    peak,n=points.most_common(1)[0]
    addresses={(str(r['house']),r['street']) for r in data['licences'] if (r['lat'],r['lon'])==peak}
    assert addresses=={('19705','FRASER HWY')} and n==114
    total=sum(points.values())
    shared=sum(v for v in points.values() if v>1)
    cards,add=collection('langley','Langley business licences','Township of Langley',
        'https://data-tol.opendata.arcgis.com/datasets/c80ce8a03364426aa301ca888f149272','Business licences · December 4, 2026 capture')
    method='Group mapped licence rows by their published latitude and longitude. A shared point can cover several units. Unmapped rows are excluded. Search 19705 Fraser Hwy in Langley Trades to see an example. Later captures can change.'
    add('one-dot','langleytrades/?q=19705+Fraser+Hwy#map','How many licences fit under one dot?',
        'In the December 4, 2026 Township of Langley file, 114 business licences at 19705 Fraser Highway shared a single map point.',
        method,'How many licences shared the busiest map point in the December 4 Langley capture?',str(n),['14','41','214'],
        [('Street address','19705 Fraser Highway'),('Licence rows at this point',n),('Published coordinates',str(peak))])
    add('shared','langleytrades/?q=19705+Fraser+Hwy#map','Counting dots misses licences',
        f'On December 4, 2026, {shared:,} of {total:,} mapped Township of Langley business licences shared their coordinates with another licence.',
        method,'Roughly what share of mapped Township of Langley licences shared a point on December 4, 2026?',
        f'{shared/total:.0%}',['8%','32%','94%'],[('Mapped licences',total),('Distinct points',len(points)),('Licence rows on shared points',shared)])
    return cards


if __name__ == "__main__":
    generate("langley", "langleytrades", "4a436e4797ff67003554ad09d661f78b0405921f",
             "web/data/captures/20261204T084458Z.json", "7341bf3697d13ed8b130449a1fdb7c74da68357ecc1b510710715d08b93c7cd6", mine)
