"""Mine published CoolCode snapshots independently of the offline site build."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta,timezone
import gzip,hashlib,io,json,re,time
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request,build_opener
from refresh_dates import check_url,AllowedRedirects
import latest_data,latest_public,latest_bikes,latest_roads

ROOT=Path(__file__).resolve().parents[1]
PATH=ROOT/'data/latest.json'
SOURCES={**latest_data.SOURCES,**latest_public.SOURCES,"dockdiary":latest_bikes.bikes,"roadpulse":latest_roads.roads}
LIMIT=28*1024*1024


def fetch(path):
    url='https://coolcode.ca/'+path
    check_url(url)
    for attempt in range(2):
        try:
            req=Request(url,headers={'User-Agent':'CoolCode public data highlights/1.0','Accept-Encoding':'gzip'})
            with build_opener(AllowedRedirects()).open(req,timeout=25) as res:
                raw=res.read(LIMIT+1)
            if len(raw)>LIMIT:raise ValueError('Oversize response')
            if raw.startswith(b'\x1f\x8b'):
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:raw=f.read(LIMIT+1)
            if len(raw)>LIMIT:raise ValueError('Oversize JSON')
            return json.loads(raw)
        except (OSError,ValueError,EOFError):
            if attempt:raise
            time.sleep(1)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')


def stamp(value):
    if len(value)==10:return date.fromisoformat(value).isoformat()
    return iso(latest_data.utc(value))


def eligible(when,now):
    return str(now.date()-timedelta(days=29))<=when<=iso(now)


def valid(tool,r):
    for key,limit in dict(key=300,when=45,title=220,detail=480,kind=80,publisher=100,url=2048,source=2048).items():
        if not isinstance(r[key],str) or not r[key].strip() or len(r[key])>limit:
            raise ValueError(f'Invalid {key}')
    for url in (r['url'],r['source']):
        if re.search(r'[\s\\\x00-\x1f]',url):raise ValueError('Invalid URL')
    local=urlsplit(r['url'])
    path=unquote(local.path)
    if local.netloc or local.scheme or not r['url'].startswith('/'+tool+'/') or not path.startswith('/'+tool+'/') or any(p in ('.','..') for p in path.split('/')) or '\\' in path:
        raise ValueError('Unexpected tool path')
    u=urlsplit(r['source'])
    if u.scheme!='https' or not u.hostname or u.username or u.password:raise ValueError('Expected public HTTPS source')
    if type(r['weight'])!=int or not 1<=r['weight']<=5:raise ValueError('Invalid weight')
    key=hashlib.sha256((tool+'|'+r['key']).encode()).hexdigest()[:18]
    return dict(id='item-'+key,tool=tool,when=stamp(r['when']),**{k:r[k] for k in ('kind','title','detail','url','source','publisher','weight')})


def collect(previous,now,sources=SOURCES,read=fetch):
    if now.utcoffset() is None:raise ValueError("Collection time needs an offset")
    now=now.astimezone(timezone.utc)
    checked=iso(now)
    health={}
    kept={r['id']:r for r in previous.get('items',[]) if r['tool'] in sources and eligible(r['when'],now)}
    def scan(tool):
        rows=[]
        try:
            for r in sources[tool](read):
                if eligible(stamp(r['when']),now):rows.append(valid(tool,r))
            if len({r['id'] for r in rows})!=len(rows):raise ValueError('Duplicate source key')
            return rows,None
        except Exception as exc:
            # A partial or invalid edition must not replace a working source.
            return [],str(exc)
    with ThreadPoolExecutor(6) as pool:
        for tool,(rows,error) in zip(sources,pool.map(scan,sources)):
            last=previous.get('sources',{}).get(tool,{}).get('ok')
            if error is not None:
                print(f'::warning::{tool} retained its dated stories. {error[:200]}')
            else:
                last=checked
                for row in rows:
                    old=kept.get(row['id'])
                    row['first']=old['first'] if old else checked
                    kept[row['id']]=row
                print(tool,len(rows))
            health[tool]=dict(ok=last,failed=error is not None)
    if all(x['failed'] for x in health.values()):raise RuntimeError('No usable sources. Preserve the previous edition.')
    # Limit repetitive feeds. A stable tie break avoids reshuffling on identical checks.
    buckets=defaultdict(list)
    for r in kept.values():buckets[r['tool'],r['when'][:10]].append(r)
    items=[]
    for rows in buckets.values():
        items.extend(sorted(rows,key=lambda r:(r['weight'],r['when'],r['id']),reverse=True)[:2])
    items.sort(key=lambda r:(r['when'],r['weight'],r['id']),reverse=True)
    return dict(checked=checked,sources=health,items=items)


if __name__=='__main__':
    previous=json.loads(PATH.read_text()) if PATH.exists() else {}
    result=collect(previous,datetime.now(timezone.utc))
    import apod_panel
    result['apod']=apod_panel.refresh(previous.get('apod',[]))
    tmp=PATH.with_suffix('.tmp')
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(PATH)
    print(len(result['items']),'retained highlights')
