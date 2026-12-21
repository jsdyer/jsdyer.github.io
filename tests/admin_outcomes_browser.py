"""Exercise the reporting panel with public-response fixtures, without an owner token."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[1]
REPORT = 'https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/collector-outcomes-log/collector-outcomes.json'
REPORT_API = 'https://api.github.com/repos/jsdyer/jsdyer.github.io/contents/collector-outcomes.json?ref=collector-outcomes-log'


def check_outcomes(browser, base, screenshots):
    now=datetime(2026,11,25,12,0,tzinfo=timezone.utc)
    at=now.isoformat().replace('+00:00','Z')
    row={'repo':'jsdyer/lobbytrail','workflow':'refresh.yml','titles':['Lobby Trail'],
         'status':'attention','reasons':['Latest workflow run failure'],
         'execution':{'state':'active','next_schedule':'2026-11-26T10:00:00Z','latest':{'id':42,'status':'completed','conclusion':'failure','event':'workflow_dispatch','at':at},
                      'latest_refresh':{'id':42,'status':'completed','conclusion':'failure','event':'workflow_dispatch','at':at}},
         'output':{'status':'recent','checks':[{'label':'Source checked','url':'https://coolcode.ca/lobbytrail/index.json','timestamp':at,'precision':'timestamp','status':'fresh','max_age_seconds':259200}]},
         'counts':[{'label':'Reports','value':270514,'unit':'reports'}]}
    good=json.loads(json.dumps(row));good.update(repo='jsdyer/example',titles=['Example'],status='checked',reasons=[])
    good['execution']['latest']['conclusion']=good['execution']['latest_refresh']['conclusion']='success'
    good['output']['run_alignment']='date_only'
    row['execution'].update(collection_result='failure',collection_failed_at='2026-11-25T11:40:00Z')
    row['output']['federal_export_receipt']={'status':'verified','method':'independent-https','checked_at':'2026-11-25T11:45:00Z',
        'source_date':'2026-11-24','reports':270514,'organizations':6000,'source_sha256':'c'*64,'manifest_commit':'a'*40}
    report={'version':1,'checked_at':at,'rows':[row,good],'history':[]}
    context=browser.new_context()
    try:
        page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        # The dispatch may fall back to the browser clock when CORS hides the Date header.
        page.clock.set_fixed_time(now)
        context.route('**/admin/sign-in.mjs*',lambda route:route.fulfill(content_type='text/javascript',body='''
          import {initializeOverview} from './overview.mjs';
          import {initializeIntegrity} from './integrity.mjs';
          import {initializeOutcomes} from './tool-outcomes.mjs';
          document.getElementById('gate').hidden=true;
          const root=document.getElementById('dashboard');
          root.replaceChildren(document.getElementById('dashboard-layout').content.cloneNode(true));
          root.hidden=false;
          const session={signal:new AbortController().signal,token:'browser-fixture-token'};
          const overview=initializeOverview(session);
          const catalog=await (await fetch('/assets/tool-catalog.json')).json();
          const integrity=initializeIntegrity(session,catalog,overview.observe('integrity'));
          const observe=overview.observe('outcomes');
          integrity.bind(initializeOutcomes(session,report=>{observe(report);integrity.update(report);},()=>document.body.dataset.reloaded='yes',catalog));
        '''))
        cached=json.dumps(report);raw_reads=[]
        def raw_report(route):
            raw_reads.append(route.request.url)
            route.fulfill(content_type='application/json',body=cached)
        context.route(REPORT+'*',raw_report)
        def current_report(route):
            assert route.request.headers.get('authorization')=='Bearer browser-fixture-token'
            route.fulfill(content_type='application/json',body=json.dumps(report))
        context.route(REPORT_API+'*',current_report)
        dispatches=[]
        def dispatch(route):
            dispatches.append(route.request.post_data)
            assert route.request.headers.get('authorization')=='Bearer browser-fixture-token'
            route.fulfill(status=204,headers={'Date':now.strftime('%a, %d %b %Y %H:%M:%S GMT')})
        context.route('https://api.github.com/repos/jsdyer/jsdyer.github.io/actions/workflows/service-monitor.yml/dispatches',dispatch)
        page.goto(base+'/admin/#outcomes')
        expect(page.locator('#outcomes-body tbody tr')).to_have_count(1)
        expect(page.locator('#outcomes-body tbody a[href="/lobbytrail/"]')).to_have_text('Lobby Trail')
        expect(page.locator('#outcomes-body')).to_contain_text('Published check is recent')
        expect(page.locator('#outcomes-body')).to_contain_text('270,514')
        expect(page.get_by_text('Next scheduled time at last check · 2026-11-26 10:00:00 UTC')).to_be_visible()
        expect(page.locator('#outcomes-body')).to_contain_text('Independent HTTPS source check completed 2026-11-25 11:45:00 UTC')
        page.locator('.triage button[value="reason-delay"]').click()
        expect(page.locator('#outcomes-body')).to_contain_text('No workflows match')
        page.locator('.triage button[value="review"]').click()
        expect(page.locator('#outcomes-body')).to_contain_text('after the failed hosted collection step (2026-11-25 11:40:00 UTC)')
        page.get_by_text('Dates, counts and evidence',exact=True).click()
        expect(page.get_by_role('link',name='Matching saved manifest')).to_have_attribute('href','https://github.com/jsdyer/lobbytrail/blob/'+'a'*40+'/data/seed/manifest.json')
        receipt=row['output']['federal_export_receipt']
        receipt['checked_at']='2026-11-25T11:35:00Z'
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body')).to_contain_text('before the failed hosted collection step')
        receipt['method']='independent-file-import'
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body')).to_contain_text('Independent file import')
        expect(page.locator('#outcomes-body')).not_to_contain_text('The independent check finished')
        receipt['manifest_commit']='invalid'
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body')).to_contain_text('Federal export receipt could not be verified')
        del row['output']['federal_export_receipt']
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body')).not_to_contain_text('Federal export receipt')
        page.get_by_label('Outcome results').select_option('')
        expect(page.locator('#outcomes-body tbody tr')).to_have_count(2)
        expect(page.locator('#outcomes-body')).to_contain_text('Date-only evidence cannot identify')
        good['output']['run_alignment']='permitted_cache'
        good['output']['checks'][0]['reuse']='Captured since the latest Sunday 07:43 UTC check was due.'
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body')).to_contain_text('Captured since the latest Sunday')
        expect(page.locator('#outcomes-body')).not_to_contain_text('NaN-hour')
        page.get_by_label('Find tool outcome').fill('Lobby')
        expect(page.locator('#outcomes-body tbody tr')).to_have_count(1)
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1000})
            page.locator('#outcomes').scroll_into_view_if_needed()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            page.locator('#outcomes').screenshot(path=str(screenshots/f'admin-outcomes-{width}.png'))
        page.get_by_role('button',name='Check GitHub now').click()
        expect(page.locator('.outcome-request')).to_contain_text('GitHub accepted')
        assert dispatches==['{"ref":"main"}']
        expect(page.get_by_role('button',name='Check GitHub now')).to_be_disabled()
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('.outcome-request')).to_contain_text('table still shows the saved snapshot')
        report['read_mode']='fresh'
        census=json.loads(json.dumps(row))
        census.update(repo='jsdyer/census-lens',titles=['Census Lens'],workflow='pages.yml')
        for key in ('latest','latest_refresh'):
            census['execution'][key].update(id=45441466838,at='2026-11-24T16:48:52Z')
        census['execution']['failed_steps']=['Retrieve and check source files']
        report['rows'].append(census)
        completed=now+timedelta(minutes=1)
        page.clock.set_fixed_time(completed)
        report['checked_at']=completed.isoformat().replace('+00:00','Z')
        for item in report['rows']:item['observed_at']=report['checked_at']
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('.outcome-request')).to_contain_text('fresh check has finished')
        expect(page.locator('body')).to_have_attribute('data-reloaded','yes')
        expect(page.get_by_role('button',name='Check GitHub now')).to_be_enabled()
        page.get_by_label('Outcome results').select_option('review')
        page.get_by_label('Find tool outcome').fill('Census')
        expect(page.locator('#outcomes-body tbody tr')).to_have_count(1)
        expect(page.locator('#outcomes-body tbody tr')).to_contain_text('Needs attention')
        expect(page.locator('#outcomes-body tbody tr')).to_contain_text('Retrieve and check source files')
        expect(page.locator('#outcomes-body tbody tr a[href="https://github.com/jsdyer/census-lens/actions/runs/45441466838"]')).to_have_count(2)
        census.update(status='limited', reasons=['The latest run skipped the population estimates.'])
        census['execution'].update(failed_steps=[], latest_step_check={'status':'partial','steps':[
            {'name':'Retrieve profile','conclusion':'success'},
            {'name':'Retrieve age estimates','conclusion':'skipped'}]})
        census['execution']['latest'].update(conclusion='success', event='push')
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body')).to_contain_text('The latest run skipped the population estimates.')
        page.get_by_text('Run details',exact=True).click()
        expect(page.get_by_text('Retrieve profile · success',exact=True)).to_be_visible()
        expect(page.get_by_text('Retrieve age estimates · skipped',exact=True)).to_be_visible()
        census.update(repo='jsdyer/lastmilepercentile',titles=['Last Mile'],workflow='nightly.yml')
        census['execution']['latest_step_check']={'status':'skipped','no_sample':True}
        page.get_by_role('button',name='Load saved report').click()
        page.get_by_label('Find tool outcome').fill('Last Mile')
        expect(page.locator('#outcomes-body')).to_contain_text('No new M-Lab sample was saved.')
        census.update(repo='jsdyer/documenttrail',titles=['Document Trail'],workflow='pages.yml')
        census['execution']['latest_step_check']={'status':'success'}
        census['output']['blocked_retries']=[dict(name='CRTC proceedings',checked='2026-11-25T10:11:00Z')]
        page.get_by_role('button',name='Load saved report').click()
        page.get_by_label('Find tool outcome').fill('Document Trail')
        page.get_by_text('Dates, counts and evidence',exact=True).click()
        expect(page.locator('#outcomes-body')).to_contain_text('Retry blocked · Last successful reading 2026-11-25 10:11:00 UTC')
        del census['output']['blocked_retries']
        census.update(repo='jsdyer/portwindow',titles=['Port Window'],reasons=['Some schedules are unavailable.'])
        census['execution'].update(collection_started_at=at, latest_step_check={'status':'success'})
        census['output'].update(run_alignment='predates_success',
            port_coverage={'ok':['Vancouver'],'unavailable':['Halifax'],'pending':['Charlottetown'],'retained':[]})
        page.get_by_role('button',name='Load saved report').click()
        page.get_by_label('Find tool outcome').fill('Port Window')
        page.get_by_text('Dates, counts and evidence',exact=True).click()
        expect(page.get_by_text('Unavailable to the collector · Halifax',exact=True)).to_be_visible()
        expect(page.get_by_text('Awaiting publication · Charlottetown',exact=True)).to_be_visible()
        expect(page.locator('#outcomes-body')).to_contain_text('collection step that started 2026-11-25 12:00:00 UTC')
        care=json.loads(json.dumps(row))
        care.update(repo='jsdyer/carecompass',titles=['Care Compass'],reasons=['Using earlier records for Yukon, Nunavut'])
        care['output'].update(status='stale',retained_checks=[
            dict(area='Yukon',checked_at=at,independent_checked_at=at),
            dict(area='Nunavut',checked_at='2026-11-20T10:00:00Z',indexed_review_at=at)])
        care['output']['checks']=[dict(label='Oldest automated child-care source check',status='stale',
            timestamp='2026-11-20T10:00:00Z',precision='timestamp',url='https://coolcode.ca/carecompass/data/status.json')]
        report['rows'].append(care)
        page.get_by_role('button',name='Load saved report').click()
        page.get_by_label('Find tool outcome').fill('Care Compass')
        expect(page.locator('#outcomes-body')).to_contain_text('Published check is overdue')
        expect(page.get_by_text('Oldest automated child-care source check · Last checked 2026-11-20 10:00:00 UTC',exact=True)).to_be_visible()
        expect(page.locator('#outcomes-body')).to_contain_text('Yukon · Independent full check 2026-11-25 12:00:00 UTC')
        expect(page.locator('#outcomes-body')).to_contain_text('Nunavut · Last full check 2026-11-20 10:00:00 UTC')
        expect(page.locator('#outcomes-body')).to_contain_text('Manual review of indexed copies · 2026-11-25 12:00:00 UTC')
        waits=json.loads(json.dumps(row))
        waits.update(repo='jsdyer/waitatlas',titles=['Wait Atlas'],reasons=['Using earlier records for Québec'])
        waits['output'].update(status='recent',retained_checks=[
            dict(area='Québec',checked_at='2026-11-20T11:30:00Z',independent_checked_at=at)])
        report['rows'].append(waits)
        page.get_by_role('button',name='Load saved report').click()
        page.get_by_label('Find tool outcome').fill('Wait Atlas')
        expect(page.locator('#outcomes-body')).to_contain_text('Using earlier records for Québec')
        expect(page.locator('#outcomes-body')).to_contain_text('Québec · Last successful collector check 2026-11-20 11:30:00 UTC')
        expect(page.locator('#outcomes-body')).to_contain_text('The last verified copy stayed online.')
        expect(page.locator('#outcomes-body')).to_contain_text('An independent download matched the saved file on 2026-11-25 12:00:00 UTC.')
        assert raw_reads==[], 'The cached branch download must not hide the failed Census run'
        report['checked_at']=(now-timedelta(hours=5)).isoformat().replace('+00:00','Z')
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body [role=status]').first).to_contain_text('current tool health is unknown')
        overview=page.locator('#attention-list li:has([data-source="outcomes"])')
        expect(overview.locator('strong')).to_have_text('3 issues')
        expect(overview).to_contain_text('3 to inspect · 1 with incomplete evidence')
        expect(overview).to_contain_text('Overdue')
        expect(page.locator('#outcomes-body option[value=review]')).to_have_text('Needs review (4)')
        page.locator('#integrity-panel > summary').click()
        expect(page.locator('#integrity-status')).to_contain_text('unknown')
        reading=dict(label='Records',unit='reports',url='https://coolcode.ca/lobbytrail/index.json',key='sample',
                     observed=['2026-11-25',150000],baseline=['2026-11-24',270514],issues=['record count fell by at least 20%'],since=at,runs=2)
        report['integrity']=dict(version=1,checked_at=report['checked_at'],tools=[dict(id='lobbytrail',checks=[reading],mode='snapshot')],
                                 expected_checks=1,directory_warning='',changed_definitions=[],recovered=[])
        report['visitor_checks']=dict(version=1,expected=1,checked_at=report['checked_at'],cases={
            'lobbytrail':dict(task='Verify a public example',screens={'360':'task','1280':'pass'})})
        page.locator('#integrity-load').click()
        expect(page.locator('#integrity-status')).to_contain_text('1 tool flagged')
        expect(page.locator('#integrity-results')).to_contain_text('270,514 reports')
        expect(page.locator('#integrity-results')).to_contain_text('150,000 reports')
        expect(page.locator('#integrity-alert')).to_contain_text('Overdue')
        page.locator('#integrity-coverage .visitor-results').click()
        expect(page.locator('#integrity-filter')).to_have_value('visitors')
        expect(page.locator('#integrity-results')).to_contain_text('Phone (360 px) · Unexpected result')
        expect(page.locator('#integrity-results')).to_contain_text('Desktop (1280 px) · Passed')
        page.locator('#integrity-find').fill('nomatch')
        expect(page.locator('#integrity-results')).to_contain_text('No tools match')
        page.locator('#integrity-find').fill('lobby')
        expect(page.locator('#integrity-results')).to_contain_text('2 consecutive checks')
        report['rows']=[{'bad':'result'}]
        page.get_by_role('button',name='Load saved report').click()
        expect(page.locator('#outcomes-body [role=status]').first).to_contain_text('invalid tool result')
        expect(page.locator('#outcomes-body tbody tr')).to_have_count(0)
        expect(page.locator('#integrity-status')).to_contain_text('unknown')
        assert not errors,errors
    finally:
        context.close()
