"""Exercise the homepage comparison, result picker and two cross-project joins offline."""
import gzip
import json


def check_picker(browser, url):
    page = browser.new_page(viewport={'width': 340, 'height': 820})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    for original in ('/', '/v1/'):
        page.goto(url + original)
        assert not page.locator('#fraud-heading, a[href="/results/#discover"]').count()
    page.goto(url + '/v2/')
    assert page.locator('a[href="/results/#discover"]').is_visible()
    page.locator('a[href="#fraud-heading"]').click()
    assert page.locator('[data-fraud-view=loss]').is_visible()
    page.locator('[data-rank=reports]').click()
    assert '8,403' in page.locator('[data-fraud-view=reports]').inner_text()
    page.locator('[data-rank=loss]').click()
    assert '$351M' in page.locator('[data-fraud-view=loss]').inner_text()
    assert not page.locator('[data-fraud-view=reports]').is_visible()
    assert 'summaryMetric=loss' in page.locator('[data-fraud-view=loss] a').get_attribute('href')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.goto(url + '/results/#discover')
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
    page.fill('#cf-recipient','missing')
    assert 'No matching recipient' in answer.inner_text()
    assert not errors, errors
    page.close()
