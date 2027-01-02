"""Check the private VPS bookmark on local fixtures, with every request intercepted."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect


def check_vps(browser, screenshots=None):
    root = Path(__file__).resolve().parents[1] / 'dist'
    ctx = browser.new_context(service_workers='block', viewport={'width':1280, 'height':1050})
    page = ctx.new_page()
    page.set_default_timeout(4000)
    requests, errors = [], []
    page.on('pageerror',lambda error:errors.append(str(error)))
    now = 1798798800000
    def sample(n):
        return dict(statements=n,rowsReturned=n//2,rowsChanged=n//5,errors=0)
    history=[dict(start=(now//900000-i)*900000,reports=sample(4600+(i*7%11)*111+max(0,15-abs(24-i))*381),
                  inbox=sample(1400+(i*9%7)*58)) for i in range(95,-1,-1)]
    w=dict(since=history[0]['start'],updated=now,buckets=history,days={'2027-01-01':dict(since=now-2000,reports=sample(87234),inbox=sample(13005))})
    r=dict(version=1,asOf=now,phase='live',pending=0,applied=2341,duplicates=3,lastReview=now-600000,
           receiverError=False,reviewError=False,raw=55940,lastDelivery=now-10000,throttledToday=7,
           disk=dict(total=75*2**30,free=1800*2**20),process=dict(uptime=4781,rss=89000000),
           databases=dict(reports=dict(bytes=18000000,walBytes=800000,tables=75),inbox=dict(bytes=300000,walBytes=70000,tables=5)),
           host=dict(at=now-5000,uptime=738800,cores=8,load=0.32,ramTotal=16*2**30,ramFree=9*2**30,
                     services=dict(apache=True,docker=True,watchdog=True,sources=True),backup=now-640000),workload=w)
    first=now-40*3600000
    issue=dict(tool='headlinevault',kind='TypeError',source='app.mjs',line=318,column=14,
               via='error',events=17,automated=3,first=first,last=now-2000)
    rejection=dict(tool='halifaxtimelens',kind='ReferenceError',source='other-module',line=36,column=0,
                   via='rejection',events=4,automated=0,first=first,last=now-32000)
    empty=dict(events=0,automated=0,groups=0,rows=[])
    week=dict(events=21,automated=3,groups=2,rows=[issue,rejection])
    month=dict(events=120,automated=3,groups=101,rows=[issue,rejection])
    r['browserErrors']=dict(since=first,ranges={'today':empty,'7':week,'30':month})
    r['botActivity']=dict(views=120,flagged=18,end=now,top=[dict(family='Headless browser',views=16),dict(family='Script',views=2)])
    intake_minutes=[None if i<4 else 3+(i*7)%9+max(0,6-abs(i-24))*4 for i in range(60)]
    samples=[None if i%10==0 else 3+(i*9)%13 for i in range(60)]
    local=dict(minutes=intake_minutes,masks=[None]*4+[61]+[63]*55,peak=6,peakAt=now-2160000,
               calls=sum(n or 0 for n in intake_minutes),checks=12,totals=35,polls=64,other=3,sg=10,
               errors=5,closed=1,bridge=1900,health=13,refresh=9,refreshErrors=1)
    local['events']=local['calls']-114
    visitor=dict(minutes=samples,calls=sum(n or 0 for n in samples),legacy=320,checks=120,posts=200,sg=90,sin=106,
                 errors=12,fallbackPosts=3,fallbackChecks=5,types=dict(views=113,suggestions=87))
    visitor['hosts']=dict(original=dict(calls=330,sg=91,posts=200,checks=120,backups=0,
                                         first=now-3500000,last=now-120000,lastEvent=now-180000),
                          api=dict(calls=40,sg=0,posts=0,checks=0,backups=3,
                                   first=now-3000000,last=now-60000,lastEvent=None))
    r['intake']=dict(end=now,local=local,visitor=visitor)
    r['databases']['operations']=dict(bytes=10*2**20,walBytes=2**20,tables=48)
    online=True
    history_requests=[]
    def historic_sample(period):
        if period == '7d':
            return None
        if period in ('1h','24h','30d','365d','all'):
            step,count={'1h':(60000,60),'24h':(900000,96),'30d':(86400000,30),
                        '365d':(86400000,365),'all':(86400000,400)}[period]
            start=now//step*step-step*(count-1)
        else:
            from datetime import datetime, timezone
            start=int(datetime.fromisoformat(period).replace(tzinfo=timezone.utc).timestamp()*1000)
            step,count={10:(900000,96),13:(60000,60),16:(1000,60)}[len(period)]
        def tally(n,peak,at):
            return dict(statements=n,exactStatements=n,peak=peak,peakAt=at,
                        rowsReturned=n//3,rowsChanged=n//5,errors=0)
        rows=[]
        for i in range(count):
            at=start+i*step
            if i in [5,6,7] or at>now:
                continue
            times=step//1000
            n=10+i*11%13+max(0,18-abs(i-27))*4
            peak_at=at+min(23000,step-1000)
            rows.append(dict(start=at,seconds=times,legacy=False,
                             reports=tally(n*times,n,peak_at),
                             inbox=tally(3*times,3,peak_at),combined=tally((n+3)*times,n+3,peak_at)))
        totals=dict(seconds=sum(x['seconds'] for x in rows),legacy=False)
        for db in ['reports','inbox','combined']:
            best=max((x[db] for x in rows),key=lambda x:x['peak'],default=dict(peak=None,peakAt=None))
            totals[db]=tally(sum(x[db]['statements'] for x in rows),best['peak'],best['peakAt'])
        return dict(version=1,range=period,updated=now,since=start,exactSince=start,
                    start=start,end=start+step*count,step=step,totals=totals,rows=rows)
    def intercept(route):
        req = route.request
        loc = urlsplit(req.url)
        if loc.hostname=='coolcode.ca':
            path=root / loc.path[1:]
            if path.is_dir():
                path=path/'index.html'
            if path.is_file() and root in path.resolve().parents:
                return route.fulfill(path=path,**({'content_type':'text/javascript'} if path.suffix=='.mjs' else {}))
        if req.url.startswith('https://api.coolcode.ca/admin/vps?history='):
            assert req.headers.get('authorization')=='Bearer owner-fixture'
            period=parse_qs(loc.query)['history'][0]
            history_requests.append(period)
            data=historic_sample(period)
            return route.fulfill(headers={'Access-Control-Allow-Origin':'https://coolcode.ca'},
              status=200 if data else 503,json=data or {})
        if req.url == 'https://api.coolcode.ca/admin/vps':
            assert req.headers.get('authorization')=='Bearer owner-fixture'
            requests.append(req.url)
            return route.fulfill(headers={'Access-Control-Allow-Origin':'https://coolcode.ca'},
              json=dict(checked=now,state='connected' if online else 'unreachable',report=r if online else None,
                        edge=dict(pending=0 if online else 4,oldest=None)))
        return route.abort()
    try:
        ctx.route('**/*',intercept)
        page.goto('https://coolcode.ca/admin/#vps')
        assert not requests
        page.locator('#owner-token').fill('owner-fixture')
        page.locator('#unlock').click()
        expect(page.locator('#vp-status')).to_contain_text('Reporting online',timeout=8000)
        expect(page.locator('.vp-warning')).to_contain_text('Low disk')
        expect(page.locator('.vp-cards')).to_contain_text('100,239')
        expect(page.locator('.vp-card strong').nth(3)).to_have_text('29.3 MiB')
        expect(page.locator('.vp-card strong').nth(4)).to_have_text('128')
        expect(page.locator('#vp-content')).to_contain_text('Combined SQL activity covers Reports and Inbox only.')
        for width in [1280,390,320]:
            page.set_viewport_size({'width':width,'height':1050})
            page.locator('#vp-range').select_option('24')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            assert page.locator('#vps').evaluate("e=>e.scrollWidth <= e.clientWidth+1")
            if screenshots:
                page.locator('#vps').screenshot(path=f'{screenshots}/vps-{width}.png')
        page.locator('.vp-card').nth(2).click()
        expect(page.locator('.vp-chart-title')).to_contain_text('Rows changed')
        page.locator('.vp-plot').press('Home')
        expect(page.locator('.vp-plot')).to_have_attribute('aria-valuenow','1')
        page.locator('#vp-db').select_option('inbox')
        page.locator('#vp-range').select_option('7')
        expect(page.locator('.vp-cards')).to_contain_text('13,005')
        page.locator('[data-vp-tab="server"]').click()
        expect(page.locator('.vp-boxes')).to_contain_text('Watchdog timer')
        operations=page.locator('.vp-box').filter(has_text='Operations · SQLite')
        expect(operations).to_contain_text('Write-ahead log')
        expect(operations).to_contain_text('11.0 MiB')
        expect(operations).to_contain_text('48')
        expect(page.locator('.vp-bots')).to_contain_text('18 of 120 pageviews flagged')
        expect(page.locator('.vp-bots')).to_contain_text('Ending 2027-01-01 10:20 UTC')
        expect(page.locator('.vp-bots')).to_contain_text('Headless browser 16 · Script 2')
        assert page.locator('#vps').evaluate("e=>e.scrollWidth <= e.clientWidth+1")
        if screenshots:
            page.set_viewport_size({'width':1280,'height':910})
            page.locator('#vps').screenshot(path=f'{screenshots}/vps-server.png')
        page.locator('[data-vp-tab="traffic"]').click()
        traffic=page.locator('.vp-traffic')
        expect(traffic).to_contain_text('55 of 60 minutes fully sampled')
        expect(traffic).to_contain_text('320 of')
        expect(traffic).to_contain_text('Poll refreshes sent to Worker')
        expect(traffic).to_contain_text('Emergency Worker')
        expect(traffic).to_contain_text('api.coolcode.ca')
        expect(traffic).to_contain_text('Original · workers.dev')
        expect(traffic).to_contain_text('Last /event')
        expect(traffic.locator('.vp-chart')).to_have_count(2)
        expect(traffic.locator('.vp-slot.partial')).to_have_count(1)
        slider=traffic.locator('.vp-plot').first
        slider.press('Home')
        expect(slider).to_have_attribute('aria-valuenow','1')
        expect(traffic.locator('.vp-readout').first).to_contain_text('No count available')
        for _ in range(4):
            slider.press('ArrowRight')
        expect(traffic.locator('.vp-readout').first).to_contain_text('partial minute')
        slider.press('End')
        for width in [1280,390,320]:
            page.set_viewport_size({'width':width,'height':940})
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            assert page.locator('#vps').evaluate("e=>e.scrollWidth <= e.clientWidth+1")
            if screenshots:
                page.locator('#vps').screenshot(path=f'{screenshots}/traffic-{width}.png')
        assert len(requests)==1 and not history_requests
        page.locator('[data-vp-tab="errors"]').click()
        expect(page.locator('#vp-db')).to_be_hidden()
        expect(page.locator('#vp-range')).to_be_hidden()
        expect(page.locator('#vp-error-range')).to_have_value('7')
        expect(page.locator('.vp-error-counts strong')).to_have_text(['21','2','3'])
        rows=page.locator('.vp-issues tbody tr:visible')
        expect(rows).to_have_count(2)
        expect(rows.first).to_contain_text('Line 318 · Col 14')
        expect(rows.first).to_contain_text('3 automated · 14 other')
        expect(rows.first).to_contain_text('2026-12-30')
        expect(rows.first).to_contain_text('2027-01-01')
        expect(rows.last).to_contain_text('Promise rejection')
        expect(rows.last).not_to_contain_text('Col 0')
        for width in [1280,390,320]:
            page.set_viewport_size({'width':width,'height':900})
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            assert page.locator('#vps').evaluate("e=>e.scrollWidth <= e.clientWidth+1")
            if screenshots:
                page.locator('#vps').screenshot(path=f'{screenshots}/errors-{width}.png')
        search=page.get_by_role('searchbox',name='Filter browser errors by tool')
        search.fill('Headline')
        expect(rows).to_have_count(1)
        expect(rows.first).to_contain_text('headlinevault')
        search.fill('absent')
        expect(page.locator('.vp-issue-result')).to_contain_text('No matching issues')
        expect(rows).to_have_count(0)
        search.fill('')
        page.locator('#vp-error-range').select_option('30')
        expect(page.locator('.vp-issue-result')).to_contain_text('top 2 of 101')
        page.locator('#vp-error-range').select_option('today')
        expect(page.locator('.vp-empty')).to_contain_text('No browser errors reported')
        expect(page.locator('.vp-error-counts strong')).to_have_text(['0','0','0'])
        page.locator('[data-vp-tab="overview"]').click()
        expect(page.locator('#vp-db')).to_have_value('inbox')
        expect(page.locator('#vp-range')).to_have_value('7')
        expect(page.locator('#vp-error-range')).to_be_hidden()
        assert len(requests)==1 and not history_requests
        page.locator('[data-vp-tab="history"]').click()
        expect(page.locator('.vp-history-cards strong').first).to_have_text('3')
        assert history_requests==['1h']
        page.locator('#vp-db').select_option('both')
        expect(page.locator('.vp-history-cards strong').first).to_have_text('96')
        expect(page.locator('#vp-content')).to_contain_text('Combined SQL history covers Reports and Inbox only.')
        assert history_requests==['1h']
        expect(page.locator('.vp-slot.missing')).to_have_count(3)
        for width in [1280,390,320]:
            page.set_viewport_size({'width':width,'height':960})
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            assert page.locator('#vps').evaluate("e=>e.scrollWidth <= e.clientWidth+1")
            if screenshots:
                page.locator('#vps').screenshot(path=f'{screenshots}/qps-{width}.png')
        page.locator('.vp-plot').press('Home')
        page.locator('.vp-plot').press('ArrowRight')
        expect(page.locator('.vp-readout')).to_contain_text('09:22 UTC')
        page.locator('.vp-explore').click()
        expect(page.locator('.vp-chart-title')).to_contain_text('Each second')
        assert history_requests[-1]=='2027-01-01T09:22'
        expect(page.locator('.vp-plot')).to_have_attribute('aria-valuemax','60')
        page.locator('#vp-history-back').click()
        expect(page.locator('.vp-chart-title')).to_contain_text('Each minute')
        page.locator('#vp-history-range').select_option('30d')
        expect(page.locator('.vp-chart-title')).to_contain_text('Daily')
        page.locator('.vp-peak').click()
        expect(page.locator('.vp-chart-title')).to_contain_text('Each second')
        page.locator('#vp-history-date').fill('2026-12-30')
        page.locator('#vp-history-time').fill('')
        page.locator('#vp-history-jump button[type=submit]').click()
        expect(page.locator('.vp-chart-title')).to_contain_text('Every 15 minutes')
        page.locator('.vp-explore').click()
        expect(page.locator('.vp-chart-title')).to_contain_text('Each minute')
        assert history_requests[-1].startswith('2026-12-30T')
        page.locator('#vp-history-range').select_option('7d')
        expect(page.locator('#vp-content')).to_contain_text('history is unavailable')
        page.locator('#vp-history-range').select_option('365d')
        expect(page.locator('.vp-chart-title')).to_contain_text('Daily')
        expect(page.locator('.vp-plot')).to_have_attribute('aria-valuemax','365')
        page.locator('.vp-data summary').click()
        expect(page.locator('.vp-data tbody tr')).to_have_count(365)
        assert page.locator('#vps').evaluate("e=>e.scrollWidth <= e.clientWidth+1")
        page.locator('[data-vp-tab="errors"]').click()
        page.locator('#vp-error-range').select_option('7')
        del r['browserErrors']
        page.locator('#vp-refresh').click()
        expect(page.locator('.vp-empty')).to_contain_text('Install the reporting update')
        expect(rows).to_have_count(0)
        online=False
        page.locator('#vp-refresh').click()
        expect(page.locator('#vp-status')).to_contain_text('4 waiting')
        expect(page.locator('#vp-content')).to_be_empty()
        expect(page.locator('#vp-error-range')).to_be_hidden()
        assert len(requests)==3
        page.get_by_role('button',name='Lock admin').click()
        expect(page.locator('#dashboard')).to_be_hidden()
        expect(page.locator('#vps')).to_have_count(0)
        assert not errors,errors
    finally:
        ctx.close()
