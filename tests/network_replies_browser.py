"""Exercise saved replies and outbound lookups without contacting RIPEstat."""


def check_network_replies(browser, url):
    path = url + '/connections/network-replies/'
    run = dict(id='sample', at='2026-01-02T12:00:00Z', file='runs/sample.json')
    test = dict(eligible=True, probe=1, measurement=2, reached=True, target_label='Halifax',
                hops=[dict(asn='AS1', ip='192.0.2.1'), dict(asn='AS2', ip='192.0.2.2')])
    files = {'index.json': dict(captures=[run]), 'sample.json': dict(traces=[test]),
             'networks.json': [[1, 'One', True, {}, {}, 256], [2, 'Two', True, {}, {}, 0]],
             'routes.json': {'1': [['192.0.2.0/24', 42]]},
             'status.json': dict(registry='2026-01-01', v4='2026-01-02', min_peers=10)}
    for width in (320, 1100):
        page = browser.new_page(viewport=dict(width=width, height=800))
        page.route('**/data/**/*.json', lambda r: r.fulfill(json=files[r.request.url.split('/')[-1]]))
        page.goto(path)
        page.wait_for_selector('#nr-ip')
        assert '192.0.2.0/24' in page.inner_text('#nr-detail')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#nr-list button').last.click()
        page.reload()
        page.wait_for_selector('#nr-ip')
        assert 'No covering range' in page.inner_text('#nr-detail')
        assert 'q=192.0.2.2&from=2025-12-27' in page.get_by_role('link', name='Who announced').get_attribute('href')
        page.route('**/runs/sample.json', lambda r: r.fulfill(status=503))
        page.reload()
        page.get_by_text('Could not load this comparison.').wait_for()
        assert not page.locator('#nr-detail').count()
        page.close()
