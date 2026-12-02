"""Summarize existing RIPE Atlas measurement 5001 results; run from any directory."""
import argparse
import bz2
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timezone
from functools import partial
import ipaddress
import json
import math
from pathlib import Path
from statistics import median
import sys
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
DAYS = ('2026-11-23', '2026-11-30')
ASN = 14593
TARGET = '193.0.14.129'
CATEGORIES = {'adjacent': 'Consecutive with AS14593', 'gap': 'Gap after AS14593',
              'outside_only': 'No earlier AS14593 reply', 'unseen': 'No identifiable outside reply'}


def get(url):
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'CoolCode Packet Detour archived study (coolcode.ca)'}), timeout=60) as response:
                return response.read()
        except (TimeoutError, URLError) as error:
            if attempt == 3 or (isinstance(error, HTTPError) and error.code < 500 and error.code != 429):
                raise
            sleep(2 ** attempt)


def probe_archive(day):
    return day.strftime('https://ftp.ripe.net/ripe/atlas/probes/archive/%Y/%m/%Y%m%d.json.bz2')


def public_v4(address):
    try:
        ip = ipaddress.IPv4Address(address)
    except (ValueError, TypeError):
        return False
    return ip.is_global and not ip.is_multicast


def origin_lookup(address, rib_time):
    query = urlencode({'resource': address, 'timestamp': rib_time})
    doc = json.loads(get(f'https://stat.ripe.net/data/routing-status/data.json?{query}'))
    if doc.get('status') != 'ok':
        raise ValueError('Unsuccessful RIPEstat result')
    data = doc['data']
    if data['query_time'].rstrip('Z') != rib_time:
        raise ValueError('RIPEstat returned a different RIB time')
    origins = {entry['origin'] for entry in (data.get('origins') or [])}
    if len(origins) == 1 and data.get('resource') and ipaddress.IPv4Address(address) in ipaddress.ip_network(data['resource'], strict=False):
        return int(origins.pop())
    return None


def replies(hop):
    return [reply for reply in (hop.get('result') or []) if reply.get('from') and 'late' not in reply]


def inspect_trace(trace, origins):
    hops = Counter()
    category, outside, last_source = 'unseen', None, None
    times = []
    for hop in sorted(trace.get('result') or [], key=lambda item: item['hop']):
        ttl = hop['hop']
        responders = replies(hop)
        for reply in responders:
            rtt = reply.get('rtt')
            if reply['from'] == TARGET and isinstance(rtt, (int, float)) and math.isfinite(rtt) and rtt >= 0:
                times.append(rtt)
        mapped = {origins.get(reply['from']) for reply in responders}
        if not mapped:
            hops['silent'] += 1
            continue
        if None in mapped or len(mapped) != 1:
            hops['unresolved'] += 1
            continue
        hops['mapped'] += 1
        asn = mapped.pop()
        if outside is not None:
            continue
        if asn == ASN:
            last_source = ttl
        else:
            outside = asn
            if last_source is None:
                category = 'outside_only'
            elif last_source == ttl - 1:
                category = 'adjacent'
            else:
                category = 'gap'
    return category, outside, median(times) if times else None, hops


def stats(members):
    times = [rtt for _, rtt in members if rtt is not None]
    return {'traces': len(members), 'probes': len({probe for probe, _ in members}), 'timed_destinations': len(times),
            'median_rtt_ms': round(median(times), 3) if times else None}


def summarize(records, origins):
    groups = defaultdict(list)
    all_members = []
    hops = Counter()
    for trace in records:
        category, outside, rtt, coverage = inspect_trace(trace, origins)
        member = trace['prb_id'], rtt
        groups[category, outside].append(member)
        all_members.append(member)
        hops.update(coverage)
    rows = [{'evidence': label, 'outside_asn': asn, **stats(members)} for (label, asn), members in groups.items()]
    rows.sort(key=lambda row: (list(CATEGORIES).index(row['evidence']), row['outside_asn'] or 0))
    return {**stats(all_members), 'hops': {key: hops[key] for key in ('mapped', 'silent', 'unresolved')}, 'groups': rows}


def collect(day):
    start = datetime.combine(day, time(8), tzinfo=timezone.utc)
    rib = start.strftime('%Y-%m-%dT%H:%M:%S')
    since, until = int(start.timestamp()), int(start.timestamp()) + 4 * 3600
    archive = json.loads(bz2.decompress(get(probe_archive(day))))
    probes = [p for p in archive['objects'] if p['is_public'] and p['status'] == 1 and p.get('country_code') == 'CA' and p.get('asn_v4') == ASN]
    ids = {p['id'] for p in probes}
    if not ids:
        raise ValueError('No eligible public probes in the daily archive')
    withheld = {p.get('address_v4') for p in probes}
    params = urlencode({'probe_ids': ','.join(map(str, sorted(ids))), 'start': since, 'stop': until})
    raw = json.loads(get('https://atlas.ripe.net/api/v2/measurements/5001/results/?' + params))
    records = {}
    for row in raw:
        if row.get('prb_id') in ids and row.get('msm_id') == 5001 and row.get('dst_addr') == TARGET and row.get('af') == 4 and since <= row['timestamp'] < until:
            key = row['prb_id'], row['timestamp']
            if key in records and row != records[key]:
                raise ValueError('Conflicting duplicate archived trace')
            records[key] = row
            withheld.update([row.get('from'), row.get('src_addr')])
    if not records:
        raise ValueError('No matching archived measurement results')
    respondents = {reply['from'] for row in records.values() for hop in row.get('result', []) for reply in replies(hop)}
    addresses = sorted(address for address in respondents - withheld if public_v4(address))
    print(f'{day}: {len(records)} traces, resolving {len(addresses)} public interfaces at the historical RIB', file=sys.stderr, flush=True)
    with ThreadPoolExecutor(max_workers=4) as executor:
        origins = dict(zip(addresses, executor.map(partial(origin_lookup, rib_time=rib), addresses)))
    return {'day': day.isoformat(), 'start_utc': f'{day}T08:00:00Z', 'end_utc': f'{day}T12:00:00Z',
            'rib_time': f'{rib}Z', 'eligible_probes': len(ids), **summarize(records.values(), origins)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', nargs='+', default=DAYS, metavar='YYYY-MM-DD')
    parser.add_argument('--output', type=Path, default=BASE / 'sample.json')
    args = parser.parse_args()
    samples = [collect(day) for day in sorted({date.fromisoformat(value) for value in args.days})]
    output = {'measurement_id': 5001, 'destination': TARGET, 'source_asn': ASN, 'source_country': 'CA', 'windows': samples}
    temp = args.output.with_suffix('.json.tmp')
    temp.write_text(json.dumps(output, indent=2) + '\n')
    temp.replace(args.output)


if __name__ == '__main__':
    main()
