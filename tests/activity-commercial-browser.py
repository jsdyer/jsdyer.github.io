"""Exercise representative app controls from a same-origin iframe, entirely offline."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import json
import os

ROOT = Path(__file__).resolve().parents[1]
TOOLS = json.loads((ROOT/'assets/activity-commercial.json').read_text())
BASE = 'https://coolcode.ca/'
FIXTURES = {
    'businessbench': """
        <input type="search" id="industry-find"><button id="industry-go">Search</button>
        <select id="region"><option value="00">Canada</option><option value="59">BC</option></select>
        <button data-region="12">Nova Scotia</button>
        <a href="./records/54192/?area=59" onclick="return false">Photography</a>
        <form id="compare">
          <button type="button" id="try-example">Example</button><p id="demo-label" hidden></p>
          <input id="revenue"><input id="expenses"><button>Calculate</button>
          <div id="margin-bars" hidden><div class="margin-label"></div></div>
        </form>
        <input id="history-rent"><p id="history-result"></p>
        <div id="books"><button data-example="7225">Restaurant</button>
        <div id="guess"><button data-sign="1">Guess</button></div><button id="book-hide" hidden>Hide</button></div>
        <script>
          const form=document.querySelector('#compare'), demo=document.querySelector('#demo-label')
          document.querySelector('#try-example').onclick=()=>{demo.hidden=false; form.requestSubmit()}
          form.oninput=()=>{demo.hidden=true; document.querySelector('#margin-bars').hidden=true}
          form.onsubmit=e=>{e.preventDefault(); document.querySelector('#margin-bars').hidden=window.invalid}
          document.querySelector('#history-rent').oninput=()=>document.querySelector('#history-result').innerHTML='<strong>Estimate</strong>'
          document.querySelector('#guess button').onclick=()=>{
            document.querySelector('#guess').hidden=true; document.querySelector('#book-hide').hidden=false
          }
        </script>
    """,
    'importtrail': """
        <form id="catalog-filter" onsubmit="return false">
          <select name="year"><option>2024</option><option>2023</option><option>private-term</option></select>
          <select name="sector"><option>Electronics</option><option>Food and drink</option></select>
          <select name="origin"><option></option><option>Brazil</option><option>private-term</option></select>
          <input name="q"><button id="run-search">Search</button>
        </form>
        <div id="suggestions"><button data-product="private-term">Example</button></div>
        <button data-aisle="apples">Apple</button>
        <form id="firms-filter"><input name="name"></form>
        <details id="edition-comparison"><summary>Compare</summary>
          <div id="compare-body"><button data-group="later"><span>Later only</span></button>
          <button data-part="both">Both</button><div class="links"><button>CSV</button></div></div>
        </details>
        <div id="pickers"><select id="origin"><option></option><option>US</option></select></div>
        <button id="share-mode">Shares</button>
    """,
    'gamblingregulatorwatch': """
        <select id="fold-day"><option>Earlier</option><option>Later</option></select>
        <input id="query"><button id="fold-groups">Group</button>
        <div id="chosen-filters"><button data-filter="actions">Actions</button></div>
        <button id="example-site">Example</button>
        <form id="site-form"><input id="site-input"><button>Check</button></form>
        <div id="site-result"></div>
        <section class="fee-card"><input id="units-aglc"><div class="fee-result"></div></section>
        <a href="./licence-fees/" onclick="return false">Fees</a>
        <details class="action-row"><summary><span>Decision</span></summary></details>
        <script>
          const form=document.querySelector('#site-form')
          document.querySelector('#example-site').onclick=()=>form.requestSubmit()
          form.onsubmit=e=>{e.preventDefault(); document.querySelector('#site-result').innerHTML='<div class="host-columns"></div>'}
          document.querySelector('#units-aglc').oninput=e=>{
            e.target.setAttribute('aria-invalid','false')
            document.querySelector('.fee-result').innerHTML='<strong>Estimate</strong>'
          }
        </script>
    """
}


def exercise(browser, tool):
    context = browser.new_context(service_workers='block')
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(5000)

    def intercept(route):
        path = urlsplit(route.request.url).path
        if path == '/'+tool+'/':
            return route.fulfill(content_type='text/html', body=FIXTURES[tool]+'<iframe hidden src="/frame"></iframe>')
        if path == '/frame':
            return route.fulfill(content_type='text/html', body="""<script type="module">
              import {observe} from '/assets/activity-tracker.mjs'
              import {commercial} from '/assets/activity-commercial.mjs'
              parent.events=[]
              observe(parent,'"""+tool+"',"+json.dumps(TOOLS[tool]['features'])+""",
                      commercial,b=>parent.events.push(b),()=>true)
              parent.ready=true
            </script>""")
        if path in ('/assets/activity-tracker.mjs','/assets/activity-commercial.mjs'):
            return route.fulfill(path=ROOT/path.strip('/'),content_type='text/javascript')
        return route.abort()

    context.route('**/*',intercept)
    page.goto(BASE+tool+'/')
    page.wait_for_function('window.ready')
    page.evaluate("document.querySelector('input').dispatchEvent(new Event('input',{bubbles:true}))")

    def marks():
        page.wait_for_timeout(40)
        events = page.evaluate('window.events')
        assert 'private-term' not in json.dumps(events)
        assert sum(bool(e.get('used')) for e in events) == int(bool(events))
        items = [m for e in events for m in e['marks']]
        seen = [m['id'] for m in items if m.get('first')]
        assert len(seen) == len(set(seen))
        return [(m['id'],m.get('choice')) for m in items]

    assert not marks()
    if tool == 'businessbench':
        page.click('#try-example')
        assert marks() == [('margin-demo',None)]
        page.fill('#revenue','private-term')
        page.evaluate('window.invalid=true')
        page.click('#compare button:not(#try-example)')
        assert marks()[-1] == ('margin-start',None)
        page.evaluate('window.invalid=false')
        page.click('#compare button:not(#try-example)')
        assert marks()[-1] == ('margin-done',None)
        # Native key events exercise the trust check. select_option is synthetic.
        page.press('#region','End')
        page.click('button[data-region]')
        page.click('a')
        page.fill('#history-rent','private-term')
        page.click('#books [data-example]')
        page.click('#guess button')
        page.fill('#industry-find','private-term')
        page.locator('#industry-find').blur()
        assert ('industry-search',None) in marks()
        page.click('#industry-go')
        assert set(marks()) >= {('region','bc'),('region','ns'),('industry','professional'),
                                ('industry','hospitality'),('lease-start',None),('lease-done',None),
                                ('puzzle-start',None),('puzzle-done',None)}
    elif tool == 'importtrail':
        page.fill('[name=q]','private-term')
        page.press('[name=year]','End')
        page.evaluate("document.querySelector('#catalog-filter').requestSubmit()")
        assert not marks()
        page.press('[name=q]','Enter')
        page.click('#suggestions button')
        assert set(marks()) == {('catalog-search',None),('catalog-example',None)}
        page.press('[name=year]','ArrowUp')
        page.press('[name=sector]','End')
        page.press('[name=origin]','ArrowDown')
        page.press('[name=origin]','End')
        page.press('#origin','End')
        page.click('[data-aisle]')
        page.fill('[name=name]','private-term')
        page.click('summary')
        page.click('[data-group] span')
        page.click('[data-part]')
        page.click('[data-group]')
        page.click('.links button')
        page.click('#share-mode')
        result = marks()
        assert result.count(('compare-group','later')) == 1
        assert set(result) >= {('sector','food'),('origin','br'),('origin','us'),('year','y2023'),
                               ('aisle','apples'),('firm-filter',None),('compare-start',None),
                               ('compare-group','both'),('export','comparison'),('units','share')}
    else:
        page.click('#example-site')
        assert marks() == [('example',None)]
        page.fill('#query','private-term')
        page.press('#fold-day','End')
        page.click('#fold-groups')
        page.click('[data-filter]')
        page.fill('#site-input','private-term')
        page.press('#site-input','Enter')
        page.click('a')
        page.click('summary span')
        page.fill('#units-aglc','private-term')
        assert set(marks()) >= {('directory',None),('operator',None),('grouping','operator'),('records','actions'),
                                ('website-start',None),('website-done',None),('fees',None),
                                ('detail',None),('fee-start',None),('fee-done',None)}
    assert not errors,errors
    context.close()
    print(tool,'passed')


if __name__ == '__main__':
    with sync_playwright() as p:
        chrome = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        for name in FIXTURES:
            exercise(chrome,name)
        chrome.close()
