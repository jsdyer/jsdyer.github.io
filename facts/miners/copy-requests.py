"""Read a dated summary produced from Treasury Board informal request counts."""
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    d = json.loads(raw)
    assert d['sourceUpdated'] == '2026-10-07'
    a,b = d['examples']
    assert a['counts'] == {'2025-02':999, '2025-07':1}
    assert b['reference'] == 'A-2019-83837' and sum(b['counts'].values()) == 44
    assert len(b['counts']) == 26 and min(b['counts'].values()) > 0
    assert (d['requests'],d['packages'],d['singleRequest'],d['topTen']) == (146935,58806,26940,1581)
    cards, add = collection('copy-requests','Federal record requests','Treasury Board of Canada Secretariat',
                            d['source'],'September 2019 to September 2026 · October 7 file')
    guide = 'atip/atippopularity/request-patterns/'
    note = 'Count informal requests for copies of previously released records. The totals cannot identify individual readers or explain a spike.'
    add('tree',guide+'#tree','One remarkable month in Port Hope',
        'A Port Hope tree protection plan had 1,000 recorded copy requests in the October 2026 federal file. Of those, 999 were in February 2025.',
        note,'How many of the 1,000 requests for the tree plan were recorded in February 2025?',
        999,['1','26','500'],[('February 2025',999),('July 2025',1),('Reference',a['reference'])])
    cards[-1]['evidence'][-1]['url'] = a['source']
    add('training',guide+'#visa','A release that kept appearing',
        'A federal release about visa officer training and study permits had 44 copy requests across 26 reporting months in the October 2026 file.',
        'Count distinct months with a positive count for this package. The months can be far apart.',
        'Across how many months did the visa training package record requests?',26,['2','12','44'],
        [('Months with requests',26),('Total requests',44),('Reference',b['reference'])])
    cards[-1]['evidence'][-1]['url'] = b['source']
    add('share',guide,'How much attention went to the top ten?',
        'The ten most requested federal releases accounted for just 1.08% of recorded informal copy requests in the October 2026 Treasury Board file.',
        'Add the ten largest package totals and divide by all recorded requests in the same edition.',
        'What share of recorded copy requests went to the top ten releases?', '1.08%', ['10.8%','25%','51%'],
        [('Top ten','1,581'),('All requests','146,935'),('Share','1.08%')])
    add('once',guide,'Requested only once',
        'In the October 2026 federal copy request file, 26,940 of 58,806 distinct packages had exactly one recorded request.',
        'Sum each package across the available months, then count totals of one. Releases missing from the file are outside the denominator.',
        'About what fraction of packages in the file had one recorded request?', '46%', ['1%','17%','83%'],
        [('One request','26,940'),('Distinct packages','58,806')])
    return cards


if __name__ == "__main__":
    generate("copy-requests", "atippopularity", "3cd14536f0026c0f3ea36b24be6df10c0715cfd0",
             "web/examples.json", "f442cd12a5dac3a2b3f7bf1d65c4ce42a982ca7e9b0d519f85eb6b08aec7a25b", mine)
