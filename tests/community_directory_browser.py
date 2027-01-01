"""Exercise directory searches, shared links and the static fallback offline."""


def check_community_directory(browser, url):
    base = url + '/directory/'
    for width in (320, 1100):
        page = browser.new_page(viewport=dict(width=width, height=800))
        try:
            page.goto(base)
            for tool in ('feedharbour', 'channelqueue'):
                assert page.locator(f'#science a[href="/{tool}/?subject=science"]').count() == 1
            select = page.locator('#primary-care select')
            assert select.locator('option').count() == 14
            select.select_option('NS')
            assert page.locator('#primary-care a[data-goal="care"]').get_attribute('href').endswith('#goal=care&region=NS')
            page.locator('#primary-care a[data-goal="check"]').click()
            page.wait_for_selector('#ready')
            assert page.locator('#region').input_value() == 'NS'
            assert page.locator('#goal').input_value() == 'check'
            assert page.locator('meta[name="coolcode-page"]').count() == 0
            assert page.locator('script[src="/assets/tool-metrics.js"]').count() == 1
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.goto(base)
            field = page.locator('#directory-search')
            field.wait_for()
            visible = page.locator('.resource:visible')
            total = visible.count()
            assert page.locator('.resource:has(.related a)').count() == total
            field.fill('Anycast Compass')
            assert visible.locator('a[href="/anycastcompass/resolvers/"]').count() == 1
            for button in page.locator('.directory-ideas button').all():
                button.click()
                assert button.get_attribute('aria-pressed') == 'true'
                assert 0 < visible.count() < total
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.get_by_role('button', name='Linux', exact=True).click()
            assert page.url.endswith('#q=Linux')
            page.reload()
            field.wait_for()
            assert field.input_value() == 'Linux'
            assert visible.filter(has_text='Vancouver Linux Users Group').count() == 1
            field.fill('unknown-example-organization')
            assert page.locator('#no-results').is_visible()
            page.goto(base + '#halifax-municipal-archives')
            page.locator('#halifax-municipal-archives').wait_for()
            assert not field.input_value()
            for term, anchor, dest in (
                ('RouteViews', 'routeviews', '/routearchaeologist/?view=collectors'),
                ('TPUG', 'tpug', '/decadebox/retrocomputerstore/#market=CAD&model=vic-ca'),
                ('From Frequencies to Orbit', 'sarc-communicator', '/spectrum-explorer/'),
                ('Cogswell', 'halifax-aerial-photos', '/halifaxtimelens/records/'),
                ('ChromaStar', 'chromastar', '/sciencearcade/four-stars/'),
                ('IPSND', 'ipsnd', '/arcadechronicle/pinballyears/#ipsnd'),
                ('TEER', 'settlewell-noc', '/wagewindow/'),
                ('Lumo', 'lumo-meals', '/priceatlas/mealreceipt/'),
                ('Meadow Trove', 'meadow-trove', '/recreationatlas/prices/'),
                ('snowshoe loans', 'meadow-trove', '/recreationatlas/prices/'),
                ('booth fees', 'meadow-trove', '/marketweekend/vendor-fees/'),
                ('Toronto racks', 'toronto-asset-ids', '/datasetdiff/?example=bike-racks'),
                ('W3C', 'accessible-tables', '/accessreceipt/'),
                ('MTGJSON', 'mtgjson-set-list', '/cardchronicle/'),
            ):
                field.fill(term)
                item = page.locator('#'+anchor)
                assert item.is_visible() and item.locator(f'.related a[href^="{dest}"]').count() == 1
                item.locator('a.permalink').click()
                page.wait_for_selector('#'+anchor+':target')
                page.wait_for_function("() => !document.getElementById('directory-search').value")
                assert visible.count() == total
            field.fill('Québec')
            assert visible.count() > 0
            page.locator('#clear-search').click()
            assert page.url == base and visible.count() == total
        finally:
            page.close()
    page = browser.new_page(java_script_enabled=False)
    try:
        page.goto(base)
        assert page.locator('.resource:visible').count() == total
        assert page.locator('.resource:has(.related a:visible)').count() == total
        assert page.locator('#directory-search').is_hidden()
        assert page.locator('#primary-care a:visible').count() == 2
    finally:
        page.close()
