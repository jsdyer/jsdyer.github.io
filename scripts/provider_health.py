"""Observe bounded, public credential receipts. Never send a GitHub credential here."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, HTTPRedirectHandler, build_opener
import json

MANIFEST = json.loads((Path(__file__).resolve().parents[1]/'admin/provider-keys.json').read_text())
ISSUES = {
    'rejected': 'Access refused. Check the key, subscription and permissions.',
    'missing': 'Credential missing. Check the secret name and scope.',
    'quota': 'Provider limit reached. Check the reset time and request budget.',
    'upstream': 'Provider unavailable. Retry before changing the key.',
    'invalid': 'Unexpected provider response. Check the feed and parser.',
    'unreadable': 'No usable status receipt. Check the last deployment.',
    'stale': 'Provider check overdue. Check the collector or trigger.',
    'pending': 'Waiting for the first provider check.',
    'rollback': 'Older or conflicting receipt. Check the deployment.',
    'setup': 'Waiting for initial Worker credentials.',
    'optional': 'Optional key absent. Public limits apply.',
    'ok': 'Provider check passed.'
}
PROVIDER = {'ok','missing','rejected','quota','upstream','pending','invalid'}
ERR = {'missing','rejected','quota','upstream','invalid'}
def endpoint(slug, host):
    root = ('https://coolcode.ca/'+slug if host=='github'
            else 'https://coolcode-'+host+'-api.jeffdyer.workers.dev')
    return root+'/api-health.json'


class FixedOrigin(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read(url):
    try:
        r = Request(url, headers={'Accept':'application/json','Cache-Control':'no-cache',
                                  'User-Agent':'CoolCode provider health/1'})
        with build_opener(FixedOrigin).open(r, timeout=10) as response:
            if response.status!=200:
                return None
            raw=response.read(32769)
        if len(raw)<=32768:
            obj=json.loads(raw)
            if isinstance(obj,list) and len(obj)<=64:
                return obj
    except Exception:
        # Never include an exception or a response body in reports or annotations.
        pass
    return None


def date(s):
    if isinstance(s,str) and 10<len(s)<=36 and 'T' in s:
        try:
            at=datetime.fromisoformat(s)
            if at.tzinfo is not None:
                return at.astimezone(timezone.utc)
        except (ValueError,OverflowError):
            pass
    return None


def consistent_pair(spec, rows, at):
    """A rotating client ID and its secret must pass in the same request."""
    slug,label,key,_,host=spec
    for tool,product,peer,_,source in MANIFEST:
        if (tool,product,source)!=(slug,label,host) or key==peer:
            continue
        matches=[r for r in rows or [] if isinstance(r,dict) and r.get('key')==peer]
        if len(matches)!=1:
            return False
        r=matches[0]
        if r.get('status')!='ok' or date(r.get('checkedAt'))!=at or date(r.get('lastSuccessAt'))!=at:
            return False
    return True


def normalize(spec, rows, old, now):
    slug,label,key,hours,host=spec
    found=[r for r in rows or [] if isinstance(r,dict) and r.get('key')==key]
    r=found[0] if len(found)==1 else {}
    at=date(r.get('checkedAt'))
    good=date(r.get('lastSuccessAt'))
    prior=date(old.get('checkedAt'))
    success=date(old.get('lastSuccessAt'))
    status=r.get('status')
    # A successful publication or a stale CDN response cannot resolve a key error.
    if (not isinstance(status,str) or status not in PROVIDER or
        (at is None and (r.get('checkedAt') is not None or status not in ('missing','pending'))) or
        (good is None and r.get('lastSuccessAt') is not None) or
        (good and (good>now or (at and good>at))) or (at and at>now) or
        (status=='ok' and (not good or at!=good or not consistent_pair(spec,rows,at)))):
        status='unreadable'
    elif prior and at and (at<prior or (status=='ok' and old.get('blocked') and at<=prior)):
        status='rollback'
    if status in ('unreadable','rollback'):
        at,good=prior,success
    if success and (not good or success>good):
        good=success
    overdue=bool(at and (now-at).total_seconds()>3600*hours)
    if status=='ok' and overdue:
        status='stale'
    blocked=old.get('blocked') if old.get('blocked') in ERR else None
    if status in ERR:
        if status=='missing' and host!='github' and not good and not blocked:
            status='optional' if key=='OPENFIGI_API_KEY' else 'setup'
        elif blocked not in ('rejected','missing') or status in ('rejected','missing'):
            # A temporary outage does not prove that rejected credentials recovered.
            blocked=status
    if status=='ok':
        blocked=None
    # Allow one cron interval after configuration. A stuck probe must surface.
    pending=(date(old.get('pendingSince')) or now) if status=='pending' else None
    if pending and (now-pending).total_seconds()>hours*3600:
        status='stale'
    detail=ISSUES[status]
    if blocked and blocked!=status:
        detail+=' Still unresolved. '+ISSUES[blocked]
    if overdue and status in ERR:
        detail+=' Check also overdue.'
    state=('failed' if blocked else 'pass' if status=='ok' else
           'limited' if status=='optional' else 'review')
    extra={}
    if (slug=='exportneighbours' and key=='WTO_API_KEY' and status=='invalid'
            and r.get('reason') in ('old_series','missing_series','insufficient_pairs','coverage_regression')):
        extra['reason']=r['reason']
    # Only publish the numeric error code for the matching failed receipt.
    code=r.get('httpStatus')
    if status in ERR and type(code) is int and 400<=code<=599:
        extra['httpStatus']=code
    if key=='AEMET_API_KEY':
        hint=(old if status in ('unreadable','rollback') else r).get('expiryWindow')
        if hint in ('over60','within60','within30','within14','within7','expired','unknown'):
            extra['expiryWindow']=hint
    return dict(**extra,tool=slug,label=label,key=key,host=host,hours=hours,status=status,state=state,
                detail=detail,blocked=blocked,checkedAt=(at or prior).isoformat() if at or prior else None,
                lastSuccessAt=good.isoformat() if good else None,
                pendingSince=pending.isoformat() if pending else None)


def observe(previous=None, fetch=read, now=None):
    urls={endpoint(row[0],row[4]) for row in MANIFEST}
    with ThreadPoolExecutor(max_workers=5) as pool:
        answers=dict(zip(sorted(urls), pool.map(fetch, sorted(urls))))
    now=now or datetime.now(timezone.utc)
    last={r['key']:r for r in previous or []}
    return [normalize(row,answers[endpoint(row[0],row[4])],last.get(row[2],{}),now)
            for row in MANIFEST]


if __name__=='__main__':
    print(json.dumps(observe(),indent=2))
