"""Render the signed-in panel in isolation. Supply public observations, no owner token."""
from datetime import datetime, timezone
from playwright.sync_api import expect


def check_verification(browser,base,screenshots):
    for width in (360,1280):
        context=browser.new_context(viewport={'width':width,'height':1000})
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.goto(base+'/admin/?tool=gamblingregulatorwatch#verification')
        page.evaluate("""async at=>{
            const src=document.querySelector('script[type=module]').src.replace('sign-in.mjs','verification.mjs');
            const {initializeVerification}=await import(src);
            document.querySelector('#gate').hidden=true;
            const root=document.querySelector('#dashboard');
            root.replaceChildren(document.querySelector('#dashboard-layout').content.cloneNode(true));
            root.hidden=false; document.querySelector('#verification-panel').open=true;
            const catalog=await (await fetch('/assets/tool-catalog.json')).json();
            const subject='gamblingregulatorwatch';
            const tools=Object.fromEntries(catalog.map(t=>[t.id,{source:'unknown',collect:'na',import:'limited',
                publish:'pass',page:'pass',visitor:'unknown'}]));
            tools[subject].collect='failed';
            const panel=initializeVerification({signal:new AbortController().signal},catalog,()=>{});
            panel.update({checked_at:at,integrity:{tools:[]},rows:[],verification:{version:1,checked_at:at,tools,
                samples:{},delivery:{},editions:{},recovered:[],open:[{tool:subject,stage:'collect',state:'failed',
                tier:3,detail:'Earlier copy · Curaçao',observations:3,since:at,last:at}]}});
        }""",datetime.now(timezone.utc).isoformat())
        expect(page.locator('#v-path button')).to_have_count(7)
        expect(page.locator('#v-heading')).to_contain_text('Gambling Regulator Watch')
        expect(page.locator('#v-findings')).to_contain_text('Earlier copy · Curaçao')
        for step in ('source','collect','import','publish','page','render','visitor'):
            b=page.locator('#v-path [data-stage='+step+']')
            b.click()
            expect(b).to_have_attribute('aria-pressed','true')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#v-search').fill('Curacao')
        expect(page.locator('#v-tool option')).to_have_count(1)
        page.locator('#v-search').fill('not-an-existing-tool-123')
        expect(page.locator('#v-selected')).to_be_hidden()
        page.locator('#v-search').fill('')
        page.select_option('#v-filter','week')
        expect(page.locator('#v-tool option')).to_have_count(1)
        page.locator('#v-queue-count').click()
        page.locator('#v-queue button').first.click()
        expect(page.locator('#v-path [data-stage=collect]')).to_be_focused()
        assert not errors, errors
        context.close()


def check_api_keys(browser, base):
    """Exercise the actual panel without signing in or calling a provider."""
    from datetime import timedelta
    from pathlib import Path
    import json
    specs=json.loads((Path(__file__).resolve().parents[1]/'admin/provider-keys.json').read_text())
    now=datetime.now(timezone.utc)
    def ago(days):
        return (now-timedelta(days=days)).isoformat()
    key=specs[0][2]
    valid=[dict(key=k,checkedAt=ago(.025),lastSuccessAt=ago(.025),status='ok') for _,_,k,_,_ in specs]
    failed=[dict(key=key,checkedAt=ago(3),lastSuccessAt=ago(4),status='rejected',blocked='rejected'),*valid[1:]]
    report=dict(checked_at=ago(0),verification=dict(version=1,checked_at=ago(0),credentials=failed))
    count=len({(t,label,h) for t,label,_,_,h in specs})
    paths=len({(h,t if h=='github' else '') for t,_,_,_,h in specs})
    for width in (360,1280):
        context=browser.new_context(viewport={'width':width,'height':900},service_workers='block')
        page=context.new_page()
        requests=[]
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        def receipts(route):
            requests.append(route.request)
            route.fulfill(json=payload,headers={'Access-Control-Allow-Origin':'*'})
        page.route('**/api-health.json',receipts)
        page.goto(base+'/admin/#api-keys')
        await_panel="""async report=>{
            const src=document.querySelector('script[type=module]').src;
            const {initializeProviders}=await import(src.replace('sign-in.mjs','provider-health.mjs'));
            const {initializeOverview,openSection}=await import(src.replace('sign-in.mjs','overview.mjs'));
            document.querySelector('#gate').hidden=true;
            const root=document.querySelector('#dashboard');
            root.replaceChildren(document.querySelector('#dashboard-layout').content.cloneNode(true));
            root.hidden=false;
            const session={signal:new AbortController().signal};
            const overview=initializeOverview(session);
            const providers=initializeProviders(session,[],overview.observe('credentials'));
            await providers.update(report);
            openSection(location.hash);
        }"""
        page.evaluate(await_panel,report)
        expect(page.locator('#api-key-panel')).to_have_attribute('open','')
        expect(page.locator('#api-results article')).to_have_count(count)
        expect(page.locator('#attention-list li[data-level=urgent]')).to_contain_text(key)
        page.select_option('#api-filter','credentials')
        row=page.locator('#api-results article')
        expect(row).to_have_count(1)
        expect(row).to_contain_text('Access rejected')
        expect(row).to_contain_text('Check also overdue')
        expect(row).to_contain_text(ago(4)[:10])
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        for payload in ([],valid):
            page.click('#api-latest')
            expect(page.locator('#api-latest')).to_be_enabled()
            expect(row).to_have_count(0 if payload else 1)
        expect(page.locator('#api-alert')).to_be_empty()
        payload=[dict(r,checkedAt=ago(.01),status='missing' if r['key']=='NSW_WATER_API_KEY' else 'pending')
                 if r['key'].startswith('NSW_WATER_') else r for r in valid]
        page.click('#api-latest')
        expect(page.locator('#api-latest')).to_be_enabled()
        expect(row).to_have_count(1)
        expect(row).to_contain_text('Missing NSW_WATER_API_KEY.')
        expect(row.locator('code')).to_contain_text('NSW_WATER_API_SECRET')
        expect(row.get_by_text('Secret settings')).to_have_attribute('href','https://github.com/jsdyer/riverpulse/settings/secrets/actions')
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        payload=[dict(r,checkedAt=ago(.005),status='rejected') if r['key'].startswith('RTE_CLIENT_')
                 else dict(r,checkedAt=ago(.005),status='upstream',httpStatus=500) if r['key']=='WTO_API_KEY'
                 else dict(r,checkedAt=ago(.005),lastSuccessAt=ago(.005)) for r in valid]
        page.click('#api-latest')
        expect(page.locator('#api-latest')).to_be_enabled()
        expect(page.locator('#api-alert')).to_contain_text('2 provider checks failed.')
        expect(row).to_have_count(1)
        expect(row).to_contain_text('RTE_CLIENT_ID + RTE_CLIENT_SECRET')
        expect(row).to_contain_text('Check its Actual Generation subscription')
        page.select_option('#api-filter','attention')
        expect(row).to_have_count(2)
        outage=row.filter(has_text='WTO_API_KEY')
        expect(outage).to_contain_text('Provider unavailable (HTTP 500)')
        page.select_option('#api-filter','upstream')
        expect(row).to_have_count(1)
        page.select_option('#api-filter','attention')
        expect(outage.get_by_text('Collector runs')).to_have_attribute('href','https://github.com/jsdyer/exportneighbours/actions/workflows/wto.yml')
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        payload=[dict(r,checkedAt=ago(.002),status='rejected') if r['key'].startswith(('DB_CLIENT_', 'SCHIPHOL_CLIENT_'))
                 else dict(r,checkedAt=ago(.002),lastSuccessAt=ago(.002),expiryWindow='within30' if r['key']=='AEMET_API_KEY' else None)
                 for r in valid]
        page.click('#api-latest')
        expect(page.locator('#api-latest')).to_be_enabled()
        expect(row).to_have_count(3)
        expect(page.locator('#api-alert')).to_contain_text('2 provider checks failed.')
        expect(row.filter(has_text='AEMET_API_KEY')).to_contain_text('within 30 days')
        expect(row.filter(has_text='AEMET_API_KEY')).to_have_attribute('data-level','review')
        for stem in ('DB','SCHIPHOL'):
            paired=row.filter(has_text=f'{stem}_CLIENT_ID + {stem}_CLIENT_SECRET')
            expect(paired).to_have_attribute('data-level','urgent')
            expect(paired.get_by_text('Worker settings')).to_have_attribute('href','https://dash.cloudflare.com/?to=/:account/workers/services/view/coolcode-mobility-api/production/settings')
        expect(page.locator('#api-keys a[href$="/reports/latest.md"]')).to_have_count(1)
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        products={
            'BOT_RATES_TOKEN':('bankrates','Check the Interest Rates Plan token'),
            'BCCH_API_TOKEN':('bankrates','BDE token in My Account'),
            'TCMB_EVDS_API_KEY':('bankrates','EVDS3 API key'),
            'BOT_STATS_TOKEN':('datadrawer','Statistics Plan token'),
            'BOT_FX_TOKEN':('fxreceipt','Check the Exchange Rates Plan token'),
            'IATI_API_KEY':('aidatlas','IATI Datastore subscription'),
            'SOLAR_SYSTEM_API_KEY':('sciencearcade','adds the Bearer prefix'),
            'AIRNOW_API_KEY':('airpair','AirNow web service key'),
            'DATA_GOV_SG_API_KEY':('datasetexplorer','data.gov.sg API Keys dashboard'),
            'IFIXIT_API_KEY':('repairreceipt','iFixit API key'),
            'CINII_APP_ID':('researchledger','CiNii Research application ID'),
        }
        payload=[dict(r,checkedAt=ago(.001),status='rejected') if r['key'] in products
                 else dict(r,checkedAt=ago(.001),lastSuccessAt=ago(.001)) for r in valid]
        page.click('#api-latest')
        expect(page.locator('#api-latest')).to_be_enabled()
        expect(page.locator('#api-alert')).to_contain_text(f'{len(products)} provider checks failed.')
        expect(row).to_have_count(len(products))
        for name,(repo,remedy) in products.items():
            article=row.filter(has_text=name)
            expect(article).to_have_attribute('data-level','urgent')
            expect(article).to_contain_text(remedy)
            expect(article.get_by_text('Secret settings')).to_have_attribute('href',f'https://github.com/jsdyer/{repo}/settings/secrets/actions')
            expect(article.get_by_text('Collector runs')).to_have_attribute('href',f'https://github.com/jsdyer/{repo}/actions/workflows/pages.yml')
            expect(article.get_by_text('Status file')).to_have_attribute('href',f'https://coolcode.ca/{repo}/api-health.json')
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        reference={'CANLII_API_KEY':'CanLII caseBrowse','FREESOUND_API_KEY':'Freesound API key','GEOAPIFY_API_KEY':'Geoapify geocoding'}
        payload=[dict(r,checkedAt=ago(.0005),status='rejected') if r['key'] in reference
                 else dict(r,checkedAt=ago(.0005),lastSuccessAt=ago(.0005)) for r in valid]
        page.click('#api-latest')
        expect(page.locator('#api-latest')).to_be_enabled()
        expect(row).to_have_count(3)
        for name,remedy in reference.items():
            article=row.filter(has_text=name)
            expect(article).to_have_attribute('data-level','urgent')
            expect(article).to_contain_text(remedy)
            expect(article.get_by_text('Worker settings')).to_have_attribute('href','https://dash.cloudflare.com/?to=/:account/workers/services/view/coolcode-reference-api/production/settings')
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        payload=[dict(r,checkedAt=ago(0),lastSuccessAt=ago(0)) for r in valid]
        page.click('#api-latest')
        expect(page.locator('#api-latest')).to_be_enabled()
        expect(row).to_have_count(0)
        expect(page.locator('#api-alert')).to_be_empty()
        page.select_option('#api-filter','pass')
        page.fill('#api-search','PL_BDL')
        expect(row.get_by_text('Collector runs')).to_have_attribute('href','https://github.com/jsdyer/census-lens/actions/workflows/api-refresh.yml')
        page.fill('#api-search','swedavia')
        expect(row).to_have_count(3)
        page.fill('#api-search','NSW_FUEL')
        expect(row).to_have_count(1)
        expect(row.locator('code')).to_contain_text('NSW_FUEL_API_KEY + NSW_FUEL_API_SECRET')
        expect(row.get_by_text('Collector runs')).to_have_attribute('href','https://github.com/jsdyer/fuelwindow/actions/workflows/fuelcheck.yml')
        page.fill('#api-search','TRAFIKLAB_REGIONAL')
        expect(row).to_have_count(2)
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        page.fill('#api-search','GOLEMIO_API_TOKEN')
        expect(row).to_have_count(1)
        expect(row).to_contain_text('cannot confirm token validity')
        page.fill('#api-search','TRAFIKLAB_SWEDEN3')
        expect(row).to_have_count(2)
        for city in ('Helsinki', 'Portland'):
            page.fill('#api-search',city)
            expect(row).to_have_count(1)
            expect(row.get_by_text('Status file')).to_have_attribute('href','https://coolcode.ca/transitreceipt/api-health.json')
        forecast_keys=['TRIMET_APP_ID','DIGITRANSIT_SUBSCRIPTION_KEY','TRAFIKLAB_SWEDEN3_STATIC_KEY','TRAFIKLAB_SWEDEN3_RT_KEY']
        forecast_keys+=['AT_NZ_API_KEY','GOLEMIO_API_TOKEN','WMATA_API_KEY','TFNSW_API_KEY']
        forecast_keys+=['SPTRANS_API_TOKEN','IDFM_PRIM_API_KEY','TRAFIKLAB_REALTIME_API_KEY','SWISS_GTFS_RT_TOKEN']
        payload=[dict(r,checkedAt=ago(0),status='rejected')
                 if r['key'] in forecast_keys or r['key'].startswith(('MONTEVIDEO_','BARENTSWATCH_')) else r for r in payload]
        page.fill('#api-search','')
        page.select_option('#api-filter','credentials')
        page.click('#api-latest')
        expect(page.locator('#api-latest')).to_be_enabled()
        expect(row).to_have_count(len(forecast_keys)+3)
        polar=row.filter(has_text='BARENTSWATCH_CLIENT_ID + BARENTSWATCH_CLIENT_SECRET')
        expect(polar).to_have_attribute('data-level','urgent')
        expect(polar).to_contain_text('general api scope')
        expect(polar).to_contain_text('full Client ID')
        expect(polar.get_by_text('Collector runs')).to_have_attribute(
            'href','https://github.com/jsdyer/warningreplay/actions/workflows/pages.yml')
        for product,repo,flow,app in [('BEACHES','beachsheet','montevideo','Playas'),
                                      ('TRANSPORT','transitreceipt','pages','Transporte Público')]:
            prefix=f'MONTEVIDEO_{product}_CLIENT_'
            failed_pair=row.filter(has_text=prefix+'ID + '+prefix+'SECRET')
            expect(failed_pair).to_have_attribute('data-level','urgent')
            expect(failed_pair).to_contain_text('Montevideo '+app+' application')
            expect(failed_pair.get_by_text('Collector runs')).to_have_attribute(
                'href',f'https://github.com/jsdyer/{repo}/actions/workflows/{flow}.yml')
        for key_name,remedy in zip(forecast_keys,['developer appID','Digitransit subscription','Sweden 3 Static','Sweden 3 Realtime',
                                                  'Auckland Transport Realtime','Golemio PID token','Washington Metrobus','Transport for NSW',
                                                  'Olho Vivo application','PRIM dynamic API','Trafiklab Realtime APIs','tedp_gtfs_rt_plan']):
            failed_row=row.filter(has_text=key_name)
            expect(failed_row).to_have_attribute('data-level','urgent')
            expect(failed_row).to_contain_text(remedy)
            if key_name=='SWISS_GTFS_RT_TOKEN':
                expect(failed_row.get_by_text('Worker settings')).to_have_attribute('href','https://dash.cloudflare.com/?to=/:account/workers/services/view/coolcode-mobility-api/production/settings')
            else:
                expect(failed_row.get_by_text('Secret settings')).to_have_attribute('href','https://github.com/jsdyer/transitreceipt/settings/secrets/actions')
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        assert len(requests)==9*paths and not errors,(len(requests),errors)
        for req in requests:
            assert req.method=='GET' and not {'authorization','cookie','referer'}.intersection(req.all_headers())
        context.close()


def check_inventory(browser, base):
    """Use a stub owner session and controlled report shapes. Never contact GitHub."""
    import json
    import re
    from pathlib import Path
    specs=json.loads((Path(__file__).resolve().parents[1]/'admin/provider-keys.json').read_text())
    now=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    key=specs[0][2]
    binding=dict(name=key,service='jsdyer/'+specs[0][0],scope='repository',review=now[:10],
                 facts=['Expiry unknown'],alerts=[],urgent=False,confirmed=True)
    rows=[binding,dict(binding,service='jsdyer/another'),dict(binding,service='jsdyer/another',scope='environment:production'),
          dict(binding,service='demo-worker',scope='worker',name='EXAMPLE_LONG_NAME_'+'A'*52),
          dict(binding,service='example',scope='vps',name='PRIVATE_VPS_EXAMPLE',alerts=['Feed needs review']),
          dict(binding,service='jsdyer/example',scope='workflow-reference',confirmed=False),
          dict(binding,service='jsdyer/demo')]
    snapshot=dict(schema=1,checkedAt=now,asOf=now[:10],gaps=False,bindings=rows)
    checks=[dict(key=k,checkedAt=now,lastSuccessAt=now,status='ok') for _,_,k,_,_ in specs]
    report=dict(checked_at=now,verification=dict(version=1,checked_at=now,credentials=checks))
    for width in (360,1280):
        context=browser.new_context(viewport={'width':width,'height':900},service_workers='block')
        page=context.new_page()
        errors=[]
        calls=[]
        unavailable=False
        page.on('pageerror',lambda e:errors.append(str(e)))
        def intercept(route):
            req=route.request
            headers={'Access-Control-Allow-Origin':base,'Access-Control-Allow-Credentials':'true',
                     'Access-Control-Allow-Methods':'GET','Access-Control-Allow-Headers':'Authorization,X-CoolCode-Session'}
            if req.method=='OPTIONS':
                route.fulfill(status=204,headers=headers)
                return
            calls.append(req)
            route.fulfill(json={'message':'hidden detail'} if unavailable else snapshot,
                          status=(403 if width==360 else 404) if unavailable else 200,headers=headers)
        page.route(re.compile(r'^https://(api\.github\.com|api\.coolcode\.ca)/'),intercept)
        page.goto(base+'/admin/#api-keys')
        assert not calls
        page.evaluate("""async ([saved,report])=>{
            document.querySelector('#gate').hidden=true;
            const root=document.querySelector('#dashboard');
            root.replaceChildren(document.querySelector('#dashboard-layout').content.cloneNode(true));
            root.hidden=false;
            document.querySelector('#api-key-panel').open=true;
            const src=document.querySelector('script[type=module]').src;
            const {initializeProviders}=await import(src.replace('sign-in.mjs','provider-health.mjs'));
            const control=new AbortController();
            window.endInventory=()=>control.abort();
            const session={saved,signal:control.signal,token:saved?'':'fixture'};
            const provider=initializeProviders(session,[],()=>{});
            window.overviewRefresh=provider.refreshInventory;
            await Promise.all([provider.update(report),window.overviewRefresh(),window.overviewRefresh()]);
        }""",[width==360,report])
        expect(page.locator('#inventory-status')).to_contain_text('6 confirmed locations')
        assert len(calls)==1 and calls[0].method=='GET'
        if width==360:
            assert calls[0].url.endswith('/admin/saved/credential-inventory')
            assert 'authorization' not in calls[0].all_headers()
        else:
            assert calls[0].url=='https://api.github.com/repos/jsdyer/coolcode-admin/contents/reports/inventory.json?ref=main'
            assert calls[0].all_headers()['authorization']=='Bearer fixture'
        cards=page.locator('#inventory-rows article')
        expect(cards).to_have_count(6)
        page.click('#inventory-next')
        expect(cards).to_have_count(1)
        page.select_option('#inventory-filter','monitored')
        expect(cards).to_have_count(1)
        expect(cards).to_contain_text('Passed')
        page.select_option('#inventory-filter','all')
        page.get_by_role('button',name='Cloudflare 1').click()
        expect(cards).to_have_count(1)
        expect(cards).to_contain_text('Inventory only')
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        page.get_by_role('button',name='VPS 1').click()
        expect(cards).to_contain_text('Feed needs review')
        page.get_by_role('button',name='All 7').click()
        page.fill('#inventory-query','PRIVATE_VPS_EXAMPLE')
        expect(cards).to_have_count(1)
        assert page.url.endswith('#api-keys') and not page.evaluate('JSON.stringify(localStorage).includes("PRIVATE_VPS_EXAMPLE")')
        unavailable=True
        page.click('#inventory-refresh')
        refusal='403' if width==360 else '404'
        expect(page.locator('#inventory-status')).to_contain_text('unavailable. HTTP '+refusal)
        page.evaluate('() => window.overviewRefresh()')
        assert len(calls)==2
        page.click('#inventory-refresh')
        expect(page.locator('#inventory-status')).to_contain_text('unavailable. HTTP '+refusal)
        assert len(calls)==3
        expect(page.locator('#inventory-status')).to_contain_text('Contents read access')
        expect(cards).to_have_count(0)
        assert 'hidden detail' not in page.locator('#inventory').inner_text()
        expect(page.locator('#api-results article').first).to_be_visible()
        page.locator('#inventory-file').set_input_files(dict(name='inventory.json',mimeType='application/json',buffer=json.dumps(snapshot).encode()))
        expect(page.locator('#inventory-status')).to_contain_text('Local snapshot')
        page.evaluate('() => window.overviewRefresh()')
        assert len(calls)==3
        expect(page.locator('#inventory-status')).to_contain_text('Local snapshot')
        expect(cards).to_have_count(1)
        # Same key name at three locations, only the production binding was checked.
        project=dict(binding,service='example-pages',scope='pages:production',
                     facts=['Pages production check failed'],alerts=['Example access rejected'])
        preview=dict(binding,service='example-pages',scope='pages:preview')
        def open_project_snapshot():
            doc=dict(snapshot,bindings=[binding,project,preview])
            page.locator('#inventory-file').set_input_files(dict(name='inventory.json',mimeType='application/json',
                buffer=json.dumps(doc).encode()))
        page.fill('#inventory-query','')
        open_project_snapshot()
        expect(page.locator('#api-alert')).to_contain_text('A Pages production check failed.')
        page.get_by_role('button',name='Cloudflare 2').click()
        expect(cards).to_have_count(2)
        expect(cards.filter(has_text='Cloudflare Pages · example-pages · preview')).to_contain_text('Inventory only')
        page.select_option('#inventory-filter','monitored')
        expect(cards).to_have_count(1)
        expect(cards).to_have_attribute('data-level','urgent')
        expect(cards).to_contain_text('Production check failed')
        expect(cards).to_contain_text('Example access rejected')
        expect(cards.get_by_text('Pages settings')).to_have_attribute('href','https://dash.cloudflare.com/?to=/:account/pages/view/example-pages/settings/environment-variables')
        assert page.locator('#api-keys').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        project.update(facts=['Pages production check passed'],alerts=[])
        open_project_snapshot()
        expect(cards).to_contain_text('Passed at last check')
        expect(cards).to_have_attribute('data-level','quiet')
        expect(page.locator('#api-alert')).to_be_empty()
        assert len(calls)==3
        page.evaluate('endInventory()')
        expect(page.locator('#inventory')).to_be_empty()
        assert not errors,errors
        context.close()
