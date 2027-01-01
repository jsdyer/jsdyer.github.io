#!/usr/bin/env python3
"""Private traffic review from the VPS SQLite database. All times UTC.

Default is the last 60 completed minutes. Compare the same interval one day
earlier. Use --history YYYY-MM-DD for the separate direct-only archive.
Read-only. No network calls or external lookups.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import time

DATA = Path('/var/lib/coolcode-reporting')
DAY = 1440
BROWSERS = {'Headless', 'Edge', 'Opera', 'Samsung Internet', 'Firefox', 'Chrome', 'Safari', 'Other', 'Unknown'}
# Fixed public labels only. Never print arbitrary values from a browser request.
FAMILIES = {'Googlebot', 'Other Google', 'Bingbot', 'Other Bing', 'OAI-SearchBot', 'OAI-AdsBot',
            'Amzn-SearchBot', 'Amzn-User', 'GPTBot', 'ChatGPT-User', 'ClaudeBot', 'Claude-SearchBot',
            'Claude-User', 'PerplexityBot', 'Perplexity-User', 'Amazonbot', 'Applebot', 'Bytespider',
            'Meta', 'Common Crawl', 'Internet Archive', 'DuckDuckGo', 'Other search', 'SEO crawlers',
            'Link previews', 'Other crawler', 'Headless browser', 'Script', 'WebDriver',
            'Unnamed verified bot', 'unclassified'}


def stamp(minute):
    return datetime.fromtimestamp(minute*60, timezone.utc).strftime('%Y-%m-%d %H:%M')


def valid_tool(name):
    return name if re.fullmatch('[a-z0-9][a-z0-9-]{0,63}', name) else 'other'


def peak(series, start, end, length):
    """Return the largest contiguous window sum and earliest start, without bin alignment."""
    if end-start < length or not series:
        return None
    total = sum(series.get(t, 0) for t in range(start, start+length))
    best = (total, start)
    for t in range(start+length, end):
        total += series.get(t, 0) - series.get(t-length, 0)
        if total > best[0]:
            best = (total, t-length+1)
    return best


def peaks(series, start, end, seconds=False):
    values = []
    for width in ((1, 10) if seconds else (1, 10, 30)):
        found = peak(series, start, end, width)
        if found:
            n, at = found
            when = stamp(at//60) + f':{at%60:02d}' if seconds else stamp(at)
        values.append(f"{width}{'s' if seconds else 'm'} {n:,} at {when} "
                      f"({n/(width if seconds else width*60):.2f}/s)")
    return ' | '.join(values) or 'unavailable'


def exists(db, table):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()


def pulse(db, start, end):
    if not exists(db, '_cc_pulse'):
        return {}
    return dict(db.execute('SELECT second,sum(views) FROM _cc_pulse WHERE second>=? AND second<? '
                           'GROUP BY second', (start*60, end*60)))


def summary(db, start, end, archive):
    interval = (start, end)
    totals = Counter()
    tools = Counter()
    minutes = Counter()
    families = Counter()
    if archive:
        if exists(db, '_cc_pulse_minutes'):
            for minute, tool, nav, bot, views in db.execute(
                    'SELECT minute,tool,nav,bot,views FROM _cc_pulse_minutes WHERE minute>=? AND minute<?', interval):
                minutes[minute] += views
                families[bot if bot in FAMILIES else 'other'] += views
                if bot == 'unclassified' and nav in ('navigate', 'history'):
                    tools[tool] += views
                if bot != 'unclassified':
                    totals['flagged'] += views
                elif nav == 'reload':
                    totals['reloads'] += views
                totals['measured'] += views
    else:
        minutes.update(dict(db.execute("SELECT minute,sum(total) FROM count_minutes "
                                       "WHERE minute>=? AND minute<? AND type='pageview' GROUP BY minute", interval)))
        for tool, opened, measured, flagged, reloads in db.execute(
                'SELECT tool,sum(total),sum(measured),sum(flagged),sum(reloads) FROM traffic_open_minutes '
                'WHERE minute>=? AND minute<? GROUP BY tool', interval):
            tools[tool] += opened
            totals.update(measured=measured, flagged=flagged, reloads=reloads)
        for covered, actions in db.execute('SELECT opens,measured FROM action_reach_minutes '
                                            'WHERE minute>=? AND minute<?', interval):
            totals.update(covered=covered, actions=actions)
        totals['presses'] = db.execute('SELECT coalesce(sum(views),0) FROM use_minutes WHERE minute>=? AND minute<?',
                                       interval).fetchone()[0]
    totals.update(views=sum(minutes.values()), site=tools['site'], tools=sum(tools.values())-tools['site'])
    return totals, minutes, tools, families


def action_estimates(db, start, end):
    # Match readActionReach in the visitor service. The three rotating columns
    # share a generation per tool. Adding tools would count addresses twice.
    column = 'abc'[((end-1)//DAY) % 3]
    maps = defaultdict(dict)
    counts = Counter()
    for tool, measured, words in db.execute(
            f'SELECT tool,measured,{column} FROM action_reach_minutes WHERE minute>=? AND minute<? AND measured>0',
            (start,end)):
        counts[tool] += measured
        for key, mask in json.loads(words).items():
            if re.fullmatch(r'w[0-9]{1,3}', key) and int(key[1:]) < 128 and type(mask) is int:
                maps[tool][key] = maps[tool].get(key,0) | (mask & 0xffffffff)
    result = {}
    for tool,n in counts.items():
        bits = sum(mask.bit_count() for mask in maps[tool].values())
        result[tool] = (n, min(n, math.floor(0.5-4096*math.log1p(-bits/4096)))
                        if 0 < bits < 4096*0.98 else None)
    return result


def diagnostics(db, start, end, tools):
    bounds = (start,end)
    actions = action_estimates(db,start,end)
    tool_networks = defaultdict(set)
    networks, browsers, unknown = Counter(), Counter(), 0
    spread = defaultdict(set)
    coverage = 0
    for tool,asn,browser,reason,nav,views in db.execute(
            'SELECT tool,asn,browser,reason,nav,views FROM detail_minutes WHERE minute>=? AND minute<?', bounds):
        coverage += views
        if reason != 'clear' or nav not in ('navigate','history'):
            continue
        family = browser if browser in BROWSERS else 'Unknown'
        browsers[family] += views
        if type(asn) is int and 0 < asn < 4294967295:
            networks[asn] += views
            tool_networks[tool].add(asn)
            spread[family].add(asn)
        else:
            unknown += views
    print(f'Diagnostic coverage {coverage:,} views. Observed {sum(browsers.values()):,} eligible opens '
          f'across {len(networks):,} known ASNs. Missing ASN on {unknown:,} opens.')
    display = ' | '.join(f'AS{k} {n:,}' for k,n in networks.most_common(6) if n>=5)
    print('Top networks by eligible opens (minimum 5)  ' + (display or 'none'))
    display = ' | '.join(f'{name} {n:,} opens / {len(spread[name])} ASNs' for name,n in browsers.most_common(4))
    print('Common browser labels and network spread  ' + (display or 'unavailable'))
    print('Tool                         Opens    ASNs    First actions    Estimated action IPs')
    for tool,n in [(tool,n) for tool,n in tools.most_common() if tool!='site' and n>0][:8]:
        count, estimate = actions.get(tool,(0,None))
        print(f"{valid_tool(tool):<28} {n:>5,} {len(tool_networks[tool]):>7,} {count:>16,} "
              f"{estimate if estimate is not None else '-':>23}")
    print('Action IPs are per-tool estimates. Shared connections and rotating addresses affect them.')
    automation = db.execute('SELECT sum(measured),sum(checked),sum(verified),sum(declared),sum(automated) '
                            'FROM automation_minutes WHERE minute>=? AND minute<?', bounds).fetchone()
    if automation[0]:
        print('Automation signals on covered tool views  sampled {:,} | verdict available {:,} | '
              'verified {:,} | declared crawler {:,} | script, headless or WebDriver {:,}'.format(*automation))
    matches = dict(db.execute('SELECT status,sum(views) FROM crawler_minutes WHERE minute>=? AND minute<? '
                              'GROUP BY status', bounds))
    if matches:
        print('Declared crawler network lists  ' + ' | '.join(
            f'{name} {matches.get(name,0):,}' for name in ('match','outside','unavailable','unsupported')))
        print('Outside a published range is a discrepancy. A name or mismatch alone cannot establish intent.')
    # Evidence only. Do not duplicate or replace the production burst classifier.
    patterns = db.execute("""SELECT d.tool,d.browser,count(DISTINCT d.asn) FILTER(WHERE d.asn>0),
        sum(d.views),count(DISTINCT d.minute) FROM detail_minutes d
        WHERE d.minute>=? AND d.minute<? AND d.tool!='site' AND d.reason='clear' AND d.nav IN ('navigate','history')
        AND NOT EXISTS(SELECT 1 FROM use_minutes u WHERE u.minute=d.minute AND u.tool=d.tool AND u.views>0)
        AND NOT EXISTS(SELECT 1 FROM action_reach_minutes a WHERE a.minute=d.minute AND a.tool=d.tool AND a.measured>0)
        GROUP BY d.tool,d.browser HAVING sum(d.views)>=8 ORDER BY sum(d.views) DESC LIMIT 5""", bounds)
    for tool,browser,spread,n,active in patterns:
        print(f"Review  {valid_tool(tool)}  {browser if browser in BROWSERS else 'Unknown'}  "
              f"{n:,} eligible opens over {active} minute{'s' if active!=1 else ''} "
              f"from {spread} known ASN{'s' if spread!=1 else ''} "
              'in tool-minutes without a recorded press or first action.')


def quota(views, minutes):
    print('Hypothetical D1 write cost at this average pace for 24 hours. Excludes reads and other traffic.')
    for rate in (1,5,10,20):
        daily = views*DAY*rate/minutes
        print(f"  {rate:>2} row{'s' if rate>1 else ' '} per view    {daily:>12,.0f} writes/day    {daily/1000:>8.1f}% of 100,000"
              f'    5% budget reached at {5000//rate:,} views/day')


def report(db, start, end, archive=False):
    print('Private reporting review · UTC · end exclusive')
    print('Direct archive only · minute retention 365 days' if archive else
          'All recorded traffic · minute retention 48 hours · before burst, distributed and owner exclusions')
    selected = None
    prior = None
    for label,a,b in [('Selected',start,end),('Previous day',start-DAY,end-DAY)]:
        print(f'\n{label}  {stamp(a)} to {stamp(b)}')
        totals, series, tools, families = summary(db,a,b,archive)
        if not series:
            print('No retained pageview rows. Coverage unknown.')
            continue
        if label=='Selected':
            selected = totals, tools
        else:
            prior = totals
        print('Raw views {views:,} | eligible tool opens {tools:,} | eligible site opens {site:,} | '
              'flagged {flagged:,} | clear reloads {reloads:,} | classified {measured:,}'.format_map(totals))
        if not archive:
            if totals['covered'] or totals['actions']:
                print('Action-enabled opens {covered:,} | first actions {actions:,} | '
                      'first presses {presses:,}'.format_map(totals))
            else:
                print(f"No action measurements in this window. Recorded first presses {totals['presses']:,}.")
        else:
            print('Reported families  ' + ' | '.join(f'{k} {n:,}' for k,n in families.most_common(6)))
            print('Top tools by eligible opens  ' + ' | '.join(
                f'{valid_tool(k)} {n:,}' for k,n in tools.most_common(8) if k!='site'))
        print('Rolling peaks in recorded views  ' + peaks(series,a,b))
        print('Busiest minutes  ' + ' | '.join(f'{stamp(m)} {n:,}' for m,n in series.most_common(5)))
        seconds = pulse(db,a,b)
        print(f'Direct-only views at second resolution (30 days)  {sum(seconds.values()):,}  '
              + peaks(seconds,a*60,b*60,True) if seconds else 'No retained direct second samples.')
        print(f'{len(series)} of {b-a} minutes had recorded views. Gaps can also mean unavailable tracking.')
    if not selected:
        return
    totals, tools = selected
    print('\nSelected interval')
    if prior:
        print(f"Recorded change vs previous day  views {totals['views']-prior['views']:+,} | "
              f"eligible tool opens {totals['tools']-prior['tools']:+,} | "
              f"eligible site opens {totals['site']-prior['site']:+,}")
    if not archive:
        diagnostics(db,start,end,tools)
        day = stamp(end-1)[:10]
        daily = db.execute('SELECT first_seen,return_seen FROM visit_days WHERE day=?',(day,)).fetchone()
        counter = db.execute('SELECT eligible,toolShort,toolDistributed,siteShort,siteDistributed,sealed '
                             'FROM counter_days WHERE day=?',(day,)).fetchone()
        if counter:
            eligible, short, distributed, site_short, site_distributed, sealed = counter
            print(f"{day} recorded counter review ({'sealed' if sealed else 'provisional'})  "
                  f'eligible {eligible:,} | excluded short bursts {short+site_short:,} | '
                  f'excluded distributed {distributed+site_distributed:,} | '
                  f'kept {eligible-short-site_short-distributed-site_distributed:,}.')
        if daily:
            print(f'{day} entire recorded UTC date, independent of this window  '
                  f'first browser-day markers {daily[0]:,} | return markers {daily[1]:,}.')
            print('Browser storage is optional. There is no link between a return and a specific action.')
        print('Actions may follow earlier opens. No recorded action does not prove automation.')
    quota(totals['views'],end-start)


def window(args, now):
    if args.history:
        if args.through or args.minutes is not None:
            raise ValueError('Conflicting options.')
        start = int(datetime.strptime(args.history,'%Y-%m-%d').replace(tzinfo=timezone.utc).timestamp()//60)
        end = min(now,start+DAY)
        if not now-365*DAY <= start < end:
            raise ValueError('Date outside archive.')
        return start,end
    end = int(datetime.strptime(args.through,'%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc).timestamp()//60) \
        if args.through else now
    minutes = args.minutes if args.minutes is not None else 60
    if not 1<=minutes<=DAY or end>now or end-minutes < now-2*DAY:
        raise ValueError('Outside minute coverage.')
    return end-minutes,end


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minutes',type=int,help='1 to 1440 completed minutes, default 60')
    parser.add_argument('--through',metavar='YYYY-MM-DDTHH:MMZ',help='Exclusive end within retained 48 hours')
    parser.add_argument('--history',metavar='YYYY-MM-DD',help='Direct-only UTC archive date')
    args = parser.parse_args()
    try:
        start,end = window(args,int(time.time()//60))
    except ValueError:
        parser.error('Use a UTC date inside retention. --history cannot be combined with other options.')
    if os.geteuid():
        sys.exit('Run as root against the private reporting database.')
    owner = DATA.lstat()
    path = DATA/'reports.sqlite'
    info = path.lstat()
    if (not stat.S_ISDIR(owner.st_mode) or owner.st_mode & 0o077 or not stat.S_ISREG(info.st_mode)
            or info.st_uid!=owner.st_uid or info.st_mode & 0o077):
        sys.exit('Check private reporting database ownership and mode.')
    # Immutable mode would miss recent WAL transactions. A short read
    # transaction gives all comparisons the same committed snapshot.
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True, timeout=3)) as db:
        db.executescript('PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY; BEGIN')
        report(db,start,end,bool(args.history))


if __name__ == '__main__':
    try:
        main()
    except (OSError,sqlite3.Error,ValueError,TypeError,OverflowError):
        sys.exit('Review unavailable. Check live reporting status and local retention.')
