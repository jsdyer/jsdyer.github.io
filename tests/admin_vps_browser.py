"""Check the private VPS bookmark on local fixtures, with every request intercepted."""
from pathlib import Path
from urllib.parse import urlsplit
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
    def intercept(route):
        req = route.request
        loc = urlsplit(req.url)
        if loc.hostname=='coolcode.ca':
            path=root / loc.path[1:]
            if path.is_dir():
                path=path/'index.html'
            if path.is_file() and root in path.resolve().parents:
                return route.fulfill(path=path,**({'content_type':'text/javascript'} if path.suffix=='.mjs' else {}))
        if req.url == 'https://coolcode-visitor-api.jeffdyer.workers.dev/admin/vps':
            assert req.headers.get('authorization')=='Bearer owner-fixture'
            requests.append(req.url)
            online=len(requests)==1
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
        if screenshots:
            page.set_viewport_size({'width':1280,'height':910})
            page.locator('#vps').screenshot(path=f'{screenshots}/vps-server.png')
        assert len(requests)==1
        page.locator('#vp-refresh').click()
        expect(page.locator('#vp-status')).to_contain_text('4 waiting')
        expect(page.locator('.vp-boxes')).to_have_count(0)
        assert len(requests)==2
        page.get_by_role('button',name='Lock admin').click()
        expect(page.locator('#dashboard')).to_be_hidden()
        expect(page.locator('#vps')).to_have_count(0)
        assert not errors,errors
    finally:
        ctx.close()
