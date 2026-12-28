"""Exercise local protocol inputs and the archived Canadian routing measurements."""
import json
from playwright.sync_api import expect

def check_protocols(browser, url):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    try:
        page.goto(url + '/protocol-cabinet/')
        expect(page.locator('#notice')).to_contain_text('Fictional example')
        page.locator('#sort').select_option('slow')
        expect(page.locator('#explanation')).to_contain_text('900 ms')
        page.locator('[data-example="http/cached"]').click()
        page.locator('#forward').click()
        expect(page.locator('#explanation')).to_contain_text('304')
        with page.expect_download() as download:
            page.locator('#download').click()
        assert download.value.suggested_filename == 'cache-check.har'
        page.locator('#sample-box summary').click()
        page.locator('#sample').fill('{')
        page.locator('#try-edit').click()
        expect(page.locator('#notice')).to_contain_text('not valid JSON')
        page.locator('#restore').click()
        sample = page.locator('#sample').input_value().replace('shop.example','changed.example')
        page.locator('#sample').fill(sample)
        page.locator('#try-edit').click()
        expect(page.locator('#message')).to_contain_text('changed.example')
        assert page.locator('#interpretation').is_hidden() and 'changed.example' not in page.url
        page.goto(url + '/protocol-cabinet/#dns/nxdomain')
        page.reload()
        page.locator('#forward').click()
        expect(page.locator('#message')).to_contain_text('NXDOMAIN')
        page.locator('[data-protocol="smtp"]').click()
        page.locator('[data-example="smtp/zones"]').click()
        page.locator('#forward').click()
        expect(page.locator('#stamp')).to_contain_text('12 s since')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('[data-protocol="http"]').click()
        page.locator('#live').click()
        page.locator('#report').wait_for(state='visible')
        assert 'HEAD' in page.locator('#message').inner_text()
        assert '200' in page.locator('#message').inner_text()
        def entry(host, status, ms):
            return {'request': {'method':'GET', 'url':'https://'+host+'/?private=value'},
                    'response': {'status':status, 'headers':[{'name':'Set-Cookie','value':'secret'}]}, 'time': ms}
        capture = {'log': {'entries':[entry('quick.example',200,11),entry('slow.example',304,170)]}}
        page.locator('#file').set_input_files({'name':'browser.har','mimeType':'application/json','buffer':json.dumps(capture).encode()})
        page.get_by_text('2 of 2 entries',exact=True).wait_for()
        page.locator('#sort').select_option('slow')
        assert 'slow.example' in page.locator('#direction').inner_text()
        assert 'private' not in page.locator('#message').inner_text()
        assert 'secret' not in page.locator('#message').inner_text()
        page.locator('#filter').fill('quick')
        assert '1 of 2' in page.locator('#count').inner_text()
        page.locator('[data-protocol="dns"]').click()
        page.get_by_text('Paste an export or headers',exact=True).click()
        page.locator('#paste').fill(json.dumps({'Status':3,'Question':[{'name':'absent.example','type':1}]}))
        page.locator('#read').click()
        assert 'NXDOMAIN' in page.locator('#message').inner_text()
        page.locator('[data-protocol="smtp"]').click()
        page.locator('#paste').fill('Received: from two by three; Wed, 01 Jan 2020 12:01:00 GMT\nReceived: from one\n by two; Wed, 01 Jan 2020 12:00:00 GMT\n\nbody')
        page.locator('#read').click()
        expect(page.locator('#notice')).to_have_text('Pasted capture')
        expect(page.locator('#count')).to_have_text('2 of 2 entries')
        expect(page.locator('#direction')).to_have_text('Hop 1 · two')
        page.locator('#forward').click()
        expect(page.locator('#direction')).to_have_text('Hop 2 · three')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.goto(url + '/protocol-cabinet/experiments/#dns')
        expect(page.locator('#dns .exchange')).to_contain_text('old address')
        page.locator('#dns [data-preset]').click()
        expect(page.locator('#dns .exchange')).to_contain_text('Both get the new address')
        page.locator('#dns .exchange').get_by_text('Start at step 1').click()
        expect(page.locator('#dns li:visible')).to_have_count(1)
        page.locator('#dns .exchange').get_by_text('Next →').click()
        expect(page.locator('#dns li:visible')).to_have_count(2)
        for key, expected in [('http','304 Not Modified'), ('smtp','12:30 UTC'), ('tcp','110 ms')]:
            page.locator(f'main nav a[href="#{key}"]').click()
            page.locator(f'#{key} [data-preset]').click()
            expect(page.locator(f'#{key} .exchange')).to_contain_text(expected)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.goto(url + '/packet-detour/')
        assert page.locator('#hops tr').count() == 13
        assert 'probe_ids=6493' in page.locator('#source').get_attribute('href')
        page.locator('#pin').click()
        page.get_by_role('button',name='Montréal',exact=False).click()
        expect(page.locator('#comparison')).to_contain_text('Vancouver')
        page.locator('#comparison summary').click()
        expect(page.locator('#comparison details')).to_contain_text('Unlisted')
        page.locator('#forget').click()
        expect(page.locator('#comparison')).to_be_empty()
        expect(page.locator('#distance-result')).to_contain_text('Too far')
        page.locator('input[name="km"]').fill('300')
        expect(page.locator('#distance-result')).to_contain_text('fits this simple')
        page.locator('#distance-form button[type="reset"]').click()
        expect(page.locator('#distance-result')).to_contain_text('Too far')
        assert page.locator('#hops tr').count() == 9
        assert page.locator('#changes').inner_text() == 'Unknown'
        page.locator('#notes').fill('Origin | CA | 1\nIntermediate | US | 8\nReturn | CA | 14')
        page.locator('#note-form button').click()
        assert page.locator('#changes').inner_text() == '2'
        assert page.locator('#source').is_hidden()
        page.get_by_role('link', name='Compare the five Canadian routes').click()
        assert page.locator('tbody tr').count() == 5
        page.get_by_role('link', name='Saskatoon', exact=True).click()
        assert page.locator('#final-rtt').inner_text() == '0.571 ms'
        assert 'probe=7128' in page.url
        page.locator('#terminal-text').fill(' 1   <1 ms   <1 ms   <1 ms   router [192.0.2.1]\n 2   *   *   *   Request timed out.\n 3   9 ms   8 ms   13 ms   192.0.2.9')
        page.locator('#terminal-form button[type=submit]').click()
        assert page.locator('#route-title').inner_text() == 'Your terminal traceroute'
        assert page.locator('#hops tr').first.locator('td').last.inner_text() == '≤1'
        assert page.locator('#final-rtt').inner_text() == '9 ms'
        assert page.locator('#notes').input_value().startswith('router [192.0.2.1] | ? | ≤1')
        assert not page.url.split('#')[0].endswith('probe=7128') and '192.0.2' not in page.url
        page.locator('#note-form button').click()
        assert page.locator('#hops tr').first.locator('td').last.inner_text() == '≤1'
        page.locator('#terminal-text').fill('invalid')
        page.locator('#terminal-form button[type=submit]').click()
        assert page.locator('#terminal-error').is_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    finally:
        page.close()
