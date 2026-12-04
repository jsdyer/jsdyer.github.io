"""Compare two published registrations without inferring how a payment travelled."""
import gzip
import json
from _bench_snapshot import generate
from _record_cards import collection


def mine(raw):
    data=json.loads(gzip.decompress(raw))
    rows=[dict(zip(data['fields'],r,strict=True)) for r in data['rows']]
    a,b=[next(r for r in rows if r['number']==n) for n in ('M19890412','N300001939')]
    assert a['legal']==b['legal']=='PAYPAL CANADA CO.'
    assert (a['status'],b['status'])==('Ceased','Registered')
    names=[s.strip() for s in b['operating'].split(',')]
    assert names==['PAYPAL','HYPERWALLET','XOOM','BRAINTREE']
    cards,add=collection('msb','Money services registrations','FINTRAC',
        'https://fintrac-canafe.canada.ca/msb-esm/reg-eng','FINTRAC registry · file dated December 1, 2026')
    method='Compare the legal name, operating names and status on each numbered row. The registry cannot identify the processor for an individual payment. Check FINTRAC for current status.'
    add('numbers','registrationcheck/guide/#withdrawal','One legal name, two statuses',
        'In the December 1, 2026 FINTRAC file, PayPal Canada Co. appears under two numbers. One is marked Ceased and the other Registered.',
        method,'Which pair of statuses appeared for PayPal Canada Co. in the December 1, 2026 file?',
        'Ceased and Registered',['Both Registered','Both Ceased','Expired and Revoked'],
        [(r['number'],r['status']+' · initial registration '+r['initial']) for r in (a,b)])
    add('brands','registrationcheck/#msb='+b['number'],'Four names under one number',
        'PayPal, Hyperwallet, Xoom and Braintree appear together under one PayPal Canada Co. registration in FINTRAC’s December 1, 2026 file.',
        method,'Which name appears alongside PayPal, Hyperwallet and Braintree on registration N300001939 in the December 1, 2026 file?',
        'Xoom',['Wise','Interac','Stripe'],[('Registration',b['number']),('Operating names',b['operating'])])
    return cards


if __name__ == "__main__":
    generate("msb", "registrationcheck", "1f3ba9c58c6b35f5512664acb44c75e84fb55776",
             "web/data/registry.json.gz", "fa13206ea2a30850bf283182279770ecb2c359e677cedce8554bc0838a0e3f22", mine)
