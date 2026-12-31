"""Exercise owner-only snapshots offline with invented counts and names."""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect
from traffic_browser import metrics_fixture


def examples():
    first, second = '2026-12-25', '2026-12-26'
    window = {'from': first+'T23:00:00Z', 'until': second+'T04:00:00Z', 'ends': list(range(15,301,15))}
    def series(name, pauses=False):
        active = [0 if pauses and i in (4,5,6,11,12,13) else 15 for i in range(20)]
        return dict(family=name, counts=[2*n for n in active], active=active, peak=2, peakAt=0,
                    gaps=[[60,45],[165,45]] if pauses else [])
    study = dict(day=second, **{'from':second+'T02:00:00Z','until':second+'T05:00:00Z'})
    third, fourth = '2026-12-27', '2026-12-28'
    return [
        dict(id=fourth+'-airport-gap',day=fourth,until=fourth+'T06:00:00Z',
             rows=[dict(day=d,family=name,tool=tool,listed=0,unlisted=120+i) for i,(d,name) in
                   enumerate([(first,'MirendilBot'),(third,'SERankingBacklinksBot'),(fourth,'SERankingBacklinksBot')])
                   for tool in ['flightweather','gamblingregulatorwatch','lakeprofiles']]),
        dict(id=third+'-ix-ledger',day=third,tool='ix-ledger',family='GPTBot',
             days=[dict(day=second,site=6000,toolTotal=140,familyTotal=500,paired=0,opens=None),
                   dict(day=third,site=5000,toolTotal=1900,familyTotal=2000,paired=1800,opens=0)]),
        dict(id=fourth+'-sitemap-clock',day=fourth,until=fourth+'T06:00:00Z',passes=[
            dict(family=name,day=d,start=600+3600*i,duration=19,seen=82,finish=finish,tied=i==1)
            for name,d,finish in [('SeltzSitemapFetcher',third,'importtrail'),('AhrefsBot',fourth,'openseed')]
            for i in range(3)]),
        dict(id=third+'-browser-tasks',day=third,days=[
            dict(day=d,site=50000,jobs=[dict(job=job,bytes=100000000,requests=15000 if not i else 1500)
                 for i,job in enumerate(['Browser tasks','Link audit','Catalogue dates','Render checks','Delivery checks','Other checks'])])
            for d in [second,third]], windows=[dict(start=60,end=90,requests=500),dict(start=600,end=606,requests=120)]),
        dict(id=second+'-seranking-errors', **study, bins=[10]*3+[0]*8+[45]*7+[0]*7+[26]*11,
             gaps=[dict(tool='telecompulse',at=15,quiet=40,status=429,adjacent=True,jump=-60),
                   dict(tool='carecompass',at=90,quiet=35,status=404,adjacent=None,jump=None)]),
        dict(id=second+'-mj12bot', **study, bursts=[
            dict(at=3,duration=108,count=52,tool='terminalpulse',top=20),
            dict(at=93,duration=130,count=50,tool='lobbytrail',top=18),
            dict(at=131,duration=114,count=51,tool='bidwindow',top=21)]),
        dict(id=second+'-ahrefsbot', **study, passes=[
            dict(at=4,duration=18,size=35,last=22,seen=21,missing=[3]),
            dict(at=74,duration=26,size=36,last=23,seen=23,missing=[])]),
        dict(id=second+'-keenable-redirects', **study, groups=[
            dict(at=0,until=90,redirects=40,paired=33),
            dict(at=90,until=180,redirects=20,paired=18)]),
        dict(id=first+'-shapbot', day=first, steps=[[5, 30], [8, 58]], redirects=55, missing=11,
             listedBand=90, outsideBand=0),
        dict(id=second+'-perplexitybot', day=second, listed=10, unlisted=10,
             first=[[10+i//10, i] for i in range(20)], edges=[[i+1] if i<19 else [] for i in range(594)]),
        dict(id=second+'-riverbot', day=second, waves=[[3, 6, 40], [35, 38, 59]], checks=12, low=11,
             high=88, regular=11, median=33),
        dict(id=second+'-planet-papers', day=second, start=20, series=[
            dict(family='GPTBot', minutes=[12]*8, rootBand=90, distinct=None),
            dict(family='OAI-SearchBot', minutes=[13]*8, rootBand=40, distinct=11)]),
        dict(id=second+'-meta-webindexer', day=second, **window, series=[series('Swift'),series('Wren')]),
        dict(id=second+'-seranking', day=second, **window, series=[series('Pipit',True),series('Swift')]),
        {'id': second+'-baiduspider', 'day': second, 'from': second+'T01:00:00Z', 'until': second+'T02:28:00Z',
         'series': [dict(family='Finch', pages=125, json=None, scripts=10, pageBand=80, assetBand=10),
                    dict(family='Finch-render', pages=10, json=40, scripts=60, pageBand=0, assetBand=90)]}
    ]


def check_patterns(browser, width=360, dist=None):
    site = 'https://coolcode.ca'
    collector = 'https://coolcode-visitor-api.jeffdyer.workers.dev'
    root = dist or Path(__file__).resolve().parents[1] / 'dist'
    ctx = browser.new_context(viewport={'width': width, 'height': 850})
    requests, errors = [], []
    status = 200
    token = 'fictional-owner'
    through = int(datetime(2026, 12, 28, 6, tzinfo=timezone.utc).timestamp()*1000)
    signal = dict(kind='rhythm', family='Example', other=None, tool=None, volume=12,
                  metric=30, firstSeen=through-240000, lastSeen=through, active=True)
    row = dict(day='2026-12-28', through=through, captured=through+480000,
               httpCases=[dict(id='2026-12-28-http-googlebot', day='2026-12-28', family='Googlebot',
                               sampled=True, partial=True, requests=3300, missing=1300, redirects=None,
                               peak=1200, bins=[900,1200,1200]+[None]*93, top=None, gap=None,
                               reasons=['missing'])],
               sampled=True, closed=False, partial=True, signals=[
                   signal, dict(signal, kind='continuous',family='Swift',volume=998,metric=1000),
                   dict(signal,kind='render',family='Finch',other='Finch-render',volume=160,metric=70),
                   dict(signal,kind='batches',family='Skylark',volume=153,metric=3),
                   dict(signal,kind='cutoff',family='Heron',volume=44,metric=2),
                   dict(signal,kind='redirect',family='Owl',volume=60,metric=80),
                   dict(signal,kind='outside',family='Osprey',tool='flightweather',volume=1440,metric=50),
                   dict(signal,kind='focus',family='Merlin',tool='ix-ledger',volume=1800,metric=90),
                   dict(signal,kind='clock',family='Kestrel',volume=4,metric=180),
                   dict(signal,kind='self',family='CoolCode checks',volume=15000,metric=50)])
    def serve(route):
        req = route.request
        u = urlsplit(req.url)
        if req.url.startswith(site+'/'):
            file = root / u.path.strip('/')
            if file.is_dir():
                file /= 'index.html'
            if file.is_file():
                return route.fulfill(path=file, **({'content_type':'text/javascript'} if file.suffix=='.mjs' else {}))
        headers = {'Access-Control-Allow-Origin':site, 'Access-Control-Allow-Headers':'Authorization'}
        if req.url.startswith(collector+'/admin/'):
            if req.method=='OPTIONS':
                return route.fulfill(status=204, headers=headers)
            if req.header_value('Authorization')!='Bearer '+token:
                return route.fulfill(status=403, headers=headers, json={})
            if u.path=='/admin/stats':
                return route.fulfill(json=metrics_fixture(req.url), headers=headers)
            if u.path=='/admin/reports':
                return route.fulfill(json={'reports':[]}, headers=headers)
            if u.path=='/admin/patterns':
                assert not req.header_value('Referer')
                query = parse_qs(u.query)
                requests.append(query)
                start, end = query['start'][0], query['end'][0]
                return route.fulfill(status=status, headers=headers, json=dict(
                    version=1, start=start, end=end, days=[row] if start<=row['day']<=end else [],
                    distributedCases=[dict(day=row['day'],first=through//60000-60,last=through//60000-30,
                        opens=104, networks=80, browser='Chrome',
                        tools=[dict(tool='demo-one', opens=54), dict(tool='demo-two', opens=25), dict(tool='demo-three', opens=25)],
                        timeline=[[through//60000-60,49],[through//60000-45,34],[through//60000-30,21]])]
                        if start<=row['day']<=end else [],
                    cases=[] if query.get('cases')==['0'] else examples()))
        if '/public/patterns' in req.url or 'patterns.json' in req.url or 'http-cases' in req.url:
            errors.append('Accessed public feed')
        return route.fulfill(status=404, headers=headers)
    try:
        ctx.route('**/*',serve)
        p = ctx.new_page()
        p.on('pageerror',lambda err: errors.append(str(err)))
        p.clock.install(time=datetime(2026,12,28,6,11,tzinfo=timezone.utc))
        p.goto(site+'/admin/#crawler-patterns')
        p.fill('#owner-token', token)
        assert not requests
        p.click('#unlock')
        block = p.locator('#cp-panel')
        expect(block).to_contain_text('12 distinct minutes')
        wave=p.locator('#cp-distributed')
        expect(wave).to_contain_text('104 flagged opens across 80 networks')
        expect(wave).to_contain_text('05:00–05:30 UTC')
        expect(wave).to_contain_text('demo-one')
        wave.get_by_role('button',name='By 15 minutes').click()
        expect(wave.locator('.dc-bars')).to_contain_text('05:15')
        expect(wave.locator('.dc-bars')).to_contain_text('34')
        http=p.locator('#cp-http')
        expect(http.locator('.http-caption')).to_contain_text('Provisional · Through 06:00 UTC')
        expect(http.locator('figure.http-case')).to_be_visible()
        expect(http.locator('#http-choice')).to_have_value('2026-12-28-http-googlebot')
        http.locator('.hc-time').press('Home')
        expect(http.locator('.hc-reading')).to_contain_text('900 requests')
        assert block.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        expect(p.locator('#cp-choices button')).to_have_count(15)
        expect(p.locator('#cp-kind option')).to_have_count(16)
        expect(p.locator('#cp-matches')).to_contain_text('998 of 1,000 minutes')
        chart = p.locator('#cp-chart')
        expect(chart.locator('figure.watch-chart[data-watch="outside"]')).to_be_visible()
        for mode,label in [('sitemap','New in each group'),('boundary','Long route'),
                           ('rhythm','Per minute'),('split','Cumulative')]:
            choice = p.locator(f'#cp-choices button[value="{mode}"]')
            choice.press('Enter')
            chart.get_by_role('button', name=label, exact=True).click()
            expect(choice).to_have_attribute('aria-pressed','true')
            assert block.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        p.locator('#cp-days button').first.click()
        expect(p.locator('#cp-matches')).to_contain_text('No capture')
        p.locator('#cp-days button').last.click()
        signal.update(active=False,lastSeen=through-240000)
        row['signals'].append(dict(signal,kind='pauses',family='Pipit',volume=45,metric=45,
                                   firstSeen=through,lastSeen=through,active=True))
        row['signals'].append(dict(signal,kind='backoff',family='Robin',volume=52,metric=2421,
                                   firstSeen=through,lastSeen=through,active=True))
        row['httpCases'].append(dict(row['httpCases'][0], family='Common Crawl', id='2026-12-28-http-common-crawl',
                                     requests=2300, missing=0, peak=2300, bins=[2300]+[None]*95, reasons=['burst']))
        p.clock.fast_forward(241000)
        expect(p.locator('#cp-matches')).to_contain_text('Earlier only')
        expect(p.locator('#cp-status')).to_contain_text('2 new matches')
        assert requests[-1]['cases']==['0']
        expect(http.locator('#http-choice option')).to_have_count(2)
        expect(http.locator('.hc-time')).to_have_value('0')
        http.locator('#http-trigger').select_option('burst')
        expect(http.locator('#http-choice')).to_have_value('2026-12-28-http-common-crawl')
        expect(http.locator('.hc-reading')).to_contain_text('2,300 requests')
        expect(http.locator('a')).to_have_count(0)
        expect(chart.get_by_role('button',name='Cumulative')).to_have_attribute('aria-pressed','true')
        for kind,evidence in [('pauses','45 and 45 minutes'),('continuous','998 of 1,000 minutes'),
                              ('render','70 to under 80 percentage points')]:
            p.select_option('#cp-kind',kind)
            card=p.locator('.cp-hit')
            expect(card).to_contain_text('Sitewide')
            expect(card).to_contain_text(evidence)
            if kind=='pauses':
                expect(card).to_contain_text('New · Matches so far')
            if kind=='render':
                p.select_option('#cp-name','Finch-render')
            card.locator('button').click()
            expect(p.locator('#cp-choices button[aria-pressed=true]')).to_have_attribute("value",kind)
            expect(chart.locator('figure.rhythm-chart')).to_have_count(1)
            if kind=='render':
                chart.get_by_role('button',name='Requests',exact=True).click()
                expect(chart).to_contain_text('Hidden')
            else:
                chart.get_by_role('button',name='Zoom in',exact=True).click()
                expect(chart.get_by_role('button',name='Zoom out',exact=True)).to_be_visible()
                slider=chart.get_by_role('slider')
                slider.press('End')
                expect(slider).to_have_value('19')
            assert block.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        p.select_option('#cp-name','')
        for kind,evidence in [('backoff','40 min 21 s'),('batches','3 similar bursts'),
                              ('cutoff','2 passes included'),('redirect','80% to under 90%')]:
            p.select_option('#cp-kind',kind)
            expect(p.locator('#cp-rule')).to_contain_text('2026-12-27')
            expect(p.locator('#cp-overview')).to_contain_text('1 of 1')
            card=p.locator('.cp-hit')
            expect(card).to_contain_text('Sitewide')
            expect(card).to_contain_text(evidence)
            if kind=='backoff':
                expect(card).to_contain_text('New · Matches so far')
            card.locator('button').click()
            figure=chart.locator(f'figure.study-chart[data-study="{kind}"]')
            expect(figure).to_be_visible()
            before=figure.locator('.sc-status').inner_text()
            figure.locator('.sc-choices button').nth(1).click()
            expect(figure.locator('.sc-status')).not_to_have_text(before)
            if kind=='cutoff':
                scale=figure.get_by_role('slider')
                scale.press('End')
                expect(scale).to_have_value('36')
            else:
                toggle={'backoff':'Sitemap order','batches':'Busiest path','redirect':'Pair rate'}[kind]
                control=figure.get_by_role('button',name=toggle,exact=True)
                control.click()
                expect(control).to_have_attribute('aria-pressed','true')
            assert block.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        p.locator('#cp-days button').first.click()
        expect(p.locator('#cp-matches')).to_contain_text('Before monitoring')
        p.locator('#cp-rule button').click()
        expect(chart.locator('figure.study-chart[data-study="redirect"]')).to_be_visible()
        p.locator('#cp-days button').last.click()
        for kind,scope,evidence,toggle in [
                ('outside','Flight Weather','1,440 of 2,880','Lake Profiles'),
                ('focus','IX Ledger','1,800 HTTP requests','All site requests'),
                ('clock','Sitewide','about 180 minutes apart','AhrefsBot'),
                ('self','Sitewide','15,000 browser task requests','Data transfer')]:
            p.select_option('#cp-kind',kind)
            expect(p.locator('#cp-rule')).to_contain_text('2026-12-28')
            expect(p.locator('#cp-overview')).to_contain_text('1 of 1')
            card=p.locator('.cp-hit')
            expect(card).to_contain_text(scope)
            expect(card).to_contain_text(evidence)
            card.locator('button').press('Enter')
            figure=chart.locator(f'figure.watch-chart[data-watch="{kind}"]')
            expect(figure).to_be_visible()
            control=figure.get_by_role('button',name=toggle,exact=True)
            control.press('Enter')
            expect(control).to_have_attribute('aria-pressed','true')
            if kind=='clock':
                scale=figure.get_by_role('slider',name='Sitemap pass')
                scale.press('End')
                expect(scale).to_have_value('3')
            if kind=='self':
                figure.get_by_role('button',name='Time of day').press('Enter')
                scale=figure.get_by_role('slider',name='Browser task window')
                expect(scale).to_have_value('1')
                scale.press('ArrowRight')
                expect(scale).to_have_attribute('aria-valuetext','Window 2 of 2 · 10:00 to 10:06 UTC')
            assert block.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
            p.locator('#cp-compare').click()
            expect(p.locator('#cp-kind')).to_have_value(kind)
            expect(p.locator('#cp-kind')).to_be_focused()
            expect(p.locator('#cp-matches')).to_contain_text(evidence)
        p.select_option('#cp-kind','')
        p.select_option('#cp-name','Example')
        expect(p.locator('.cp-hit')).to_have_count(1)
        p.select_option('#cp-kind','boundary')
        expect(p.locator('#cp-matches')).to_contain_text('No matches')
        row['httpCases'][0]['day']='2026-12-27'
        p.clock.fast_forward(241000)
        expect(http).to_contain_text('Could not verify')
        expect(http.locator('figure')).to_have_count(0)
        expect(p.locator('#cp-matches')).to_contain_text('No matches')
        row.pop('httpCases')
        p.clock.fast_forward(241000)
        expect(http).to_contain_text('No HTTP cases returned')
        # The URL experiment is available to the owner during the UTC day it matches.
        through+=2*86400000
        row.update(day='2026-12-30',through=through,captured=through+480000,signals=[],
                   httpCases=[dict(id='2026-12-30-http-shapbot',day='2026-12-30',family='ShapBot',
                                   sampled=True,partial=True,requests=1700,missing=650,redirects=None,
                                   peak=None,bins=None,top=None,gap=dict(unique=130,paired=90),reasons=['gap'])])
        p.clock.fast_forward(2*86400000)
        expect(http.locator('.http-caption')).to_contain_text('Provisional')
        expect(http.locator('#http-choice')).to_have_value('2026-12-30-http-shapbot')
        expect(http.locator('.hc-result')).to_have_text('/salmonlines/12345-67/')
        http.get_by_role('button',name='After redirect').press('Enter')
        expect(http.locator('.hc-result')).to_have_text('/salmonlines/series/12345-67/')
        assert block.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        p.locator('#cp-panel > summary').click()
        before = len(requests)
        p.clock.fast_forward(241000)
        assert len(requests)==before
        status=403
        p.locator('#cp-panel > summary').click()
        expect(p.locator('#unlock')).to_be_visible()
        expect(block).to_have_count(0)
        assert not errors, errors
    finally:
        ctx.close()
