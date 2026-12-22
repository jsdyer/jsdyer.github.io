"""Exercise the homepage links, result picker and two cross-project joins offline."""
import gzip
import json


def check_picker(browser, url):
    page = browser.new_page(viewport={'width': 340, 'height': 820})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(url + '/v1/')
    assert not page.locator('#fraud-heading, a[href="/results/#discover"]').count()
    page.goto(url + '/')
    page.locator('.more-nav summary').click()
    discover = page.locator('a[href="/results/#discover"]')
    assert discover.is_visible()
    assert not page.locator('#fraud-heading, [data-fraud-view], a[href="#fraud-heading"]').count()
    assert page.locator('a[href="#quick-lookups"]').first.is_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    discover.click()
    page.wait_for_url(url + '/results/#discover')
    links = page.locator('#discover-results a')
    first = set(links.all_inner_texts())
    assert len(first) == 4
    page.locator('#discover-controls button[type=submit]').click()
    assert first.isdisjoint(links.all_inner_texts())
    second = links.all_inner_texts()
    page.click('#discover-back')
    assert set(links.all_inner_texts()) == first
    page.click('#discover-controls button[type=submit]')
    assert links.all_inner_texts() == second
    for preset in page.locator('#discover-topics button').all():
        preset.click()
        assert links.count() and page.locator('#discover-random').get_attribute('href').startswith('/')
        assert page.locator('#discover-back').is_disabled()
    page.fill('#discover-query','Adobe contracts')
    assert links.first.get_attribute('href') == '/connections/government-software/'
    page.fill('#discover-query','noresult12345678')
    assert not links.count()
    page.locator('#discover-controls button[type=reset]').click()
    assert links.count() == 4

    scans = [{'title':'Example','status':'ok','url':'https://example.org',
              'requests':[{'host':'example.org','service':'Adobe','failed':True}]*2},
             {'status':'unavailable'}]
    page.route('**/govtrackercensus/data/current.json', lambda r: r.fulfill(
        json={'captured_at':'2026-01-01','records':scans}))
    page.goto(url + '/connections/government-software/')
    answer = page.locator('#comparison-answer')
    answer.wait_for()
    assert '1 of 1' in answer.inner_text()
    page.fill('#brand','missing')
    assert '0 of 1' in answer.inner_text()
    page.fill('#brand','')
    assert not answer.is_visible()

    account = [['123','Simon Fraser University','BC','Burnaby',None,12000,'2025-03-31']]
    rows = [dict(recipient=account[0][1],province='BC',country='CA',owner='demo',number=num,
                 version=v,value=val,ref='test',city='Burnaby') for num,v,val in [('001',0,3),('1',1,12.34)]]
    page.route('**/charityflows/index.json.gz', lambda r:r.fulfill(body=gzip.compress(json.dumps(account).encode())))
    page.route('**/charityflows/index.json', lambda r:r.fulfill(json=account))
    page.route('**/charityflows/manifest.json', lambda r:r.fulfill(json={'built':'2026-01-01'}))
    page.route('**/granttrail/data/records.json', lambda r:r.fulfill(json=rows))
    page.goto(url + '/connections/charity-funding/')
    answer.wait_for()
    assert '$12.34' in answer.inner_text() and '$12.34' in page.locator('#cf-results').inner_text()
    assert 'province=BC' in page.locator('#cf-links a').first.get_attribute('href')
    assert page.locator('#cf-results details').count() == 1
    assert 'q=test' in page.locator('#cf-results a').first.get_attribute('href')
    # A reused number under another reference is a distinct history even
    # after a change of recipient. Never form a combined dollar amount.
    rows.extend([dict(rows[0],ref='002',value=44),
                 dict(rows[0],ref='002',version=1,value=48,recipient='Another name'),
                 dict(rows[0],owner='other',value=30)])
    page.reload()
    page.wait_for_selector('#cf-results summary')
    assert page.locator('#cf-results details').count()==3
    assert '$' not in page.locator('#comparison-answer').inner_text()
    changed=page.locator('#cf-results details').filter(has_text='Another name')
    changed.locator('summary').click()
    assert 'Check versions' in changed.inner_text()
    assert 'Agreement 001' in changed.inner_text()
    assert 'Recipient or location changes' in changed.inner_text()
    page.fill('#cf-recipient','missing')
    assert 'No matching recipient' in answer.inner_text()
    # Removed records in a bookmark must not turn into a different selection on reload.
    for saved in ('charity=123&q=Simon&recipient=gone','charity=999'):
        page.goto(url + '/connections/charity-funding/#' + saved)
        for _ in range(2):
            page.reload()
            page.wait_for_selector('#cf-search')
            assert not page.locator('#cf-results details').count()
            assert page.url.endswith('#' + saved)
    page.goto(url + '/connections/#tool=canopycensus')
    assert page.locator('#path-view .transfers a[href="#pass-tree-status"]').is_visible()
    assert page.locator('#path-view a[href="/canopycensus/"]').count() == 1
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.click('#path-view .transfers a[href="#pass-tree-status"]')
    page.wait_for_url('**/#pass-tree-status')
    page.go_back()
    page.wait_for_url('**/#tool=canopycensus')
    page.wait_for_function("document.querySelector('#path-query').value === 'Canopy Census'")
    page.fill('#path-query', 'Plant Atlas')
    page.press('#path-query', 'Enter')
    page.wait_for_url('**/#tool=plantatlas')
    for example in ['tree-status', 'plant-season']:
        page.locator(f'#path-view a[href="#pass-{example}"]').wait_for(state='visible')
    neighbour = page.locator('#path-view .path-grid > div > a:last-child').first
    target = neighbour.get_attribute('href')
    neighbour.click()
    page.wait_for_url('**/' + target)
    page.locator('#path-view .path-start a[href="/' + target.split('=')[1] + '/"]').wait_for()

    page.fill('#path-query','my-private-unmatched-input')
    assert 'No tools found' in page.inner_text('#path-count')
    assert not page.locator('#path-view a').count() and 'private' not in page.url
    page.click('#path-clear')
    assert page.locator('#path-choices a').count() and page.input_value('#path-query') == ''
    page.goto(url + '/connections/#tool=constructor')
    page.wait_for_function("document.querySelector('#path-count').innerText.includes('Tool not found')")
    page.goto(url + '/connections/#together')
    page.fill('#connection-query','music')
    for key in ('artist-history','artist-albums','canadian-recording'):
        assert page.locator('#pass-' + key).is_visible()
    assert not page.locator('#pass-paint').is_visible()
    page.fill('#connection-query','  PHOTO LAB ')
    assert page.locator('#pass-paint').is_visible()
    assert not page.locator('#pass-meeting').is_visible()
    page.fill('#connection-query','amateur radio')
    for key in ('iss-voice','storm-radio'):
        assert page.locator('#pass-' + key).is_visible()
    page.fill('#connection-query','Halifax')
    assert page.locator('#pass-band-sites').is_visible()
    assert not page.locator('#pass-iss-voice').is_visible()
    page.fill('#connection-query','zzznomatchingexamples')
    assert 'No matching examples' in page.inner_text('#connection-count')
    page.click('#connection-clear')
    assert page.locator('#pass-meeting').is_visible()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors, errors
    page.close()
