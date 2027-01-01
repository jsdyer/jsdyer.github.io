"""Exercise the real public paths without creating a pageview or limiter entry."""
import json
import sys
from pathlib import Path
import urllib.request
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cutover
from cutover import ensure, Refused

BASE = 'https://intake.coolcode.ca'


def check():
    data = cutover.healthy()
    ensure(data['phase'] == 'live' and not data['pending'] and not data.get('reviewError'),
           'Wait for live, healthy reporting.')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), cutover.seed.mirror.NoRedirect())
    origin = 'https://coolcode.ca'
    headers = {'Origin': origin, 'Content-Type': 'text/plain;cc=' + str(uuid.uuid4())}
    # A retired event category passes all transport and credential checks,
    # but short-circuits before any counter, rate or receipt write.
    request = urllib.request.Request(BASE + '/event', data=b'{"type":"missing"}', headers=headers)
    with cutover.open_probe(opener, request, 'Public event POST') as resp:
        ensure(resp.status == 204 and resp.headers.get('Access-Control-Allow-Origin') == origin,
               'Public intake failed. Inspect proxy and transform settings.')
    total = urllib.request.Request(BASE + '/total', headers={'Origin': origin})
    with cutover.open_probe(opener, total, 'Public total GET') as resp:
        result = json.loads(resp.read(4096))
        ensure(resp.status == 200 and resp.headers.get('Access-Control-Allow-Origin') == origin
               and type(result['views']) is int and result['views'] >= data['seedRaw'] and
               0 <= result['opens']['views'] <= result['filtered']['views'] <= result['views'],
               'Wait for a reviewed counter and retry.')
    poll = urllib.request.Request(BASE + '/poll', headers={'Origin': origin})
    with cutover.open_probe(opener, poll, 'Public poll GET') as resp:
        result = json.loads(resp.read(20000))
        ensure(resp.status == 200 and resp.headers.get('Access-Control-Allow-Origin') == origin
               and set(result) == {'active', 'settings', 'v2', 'ageSeconds'}
               and type(result['ageSeconds']) is int and 0 <= result['ageSeconds'] <= 1800
               and (result['active'] is None or 'choice' not in result['active']),
               'Public poll snapshot unavailable. Check the poll route and Worker.')
        print('Public poll snapshot age', result['ageSeconds'], 'seconds.')
    print('Direct event validation and public counter passed. No test view recorded. Check the published browser routes separately.')


if __name__ == '__main__':
    try:
        check()
    except Refused as err:
        sys.exit(str(err))
    except Exception as err:
        sys.exit('Public check failed (' + type(err).__name__ + '). Keep browser routing unchanged.')
