"""Test both catalogue sections without contacting publishers or GitHub."""
from playwright.sync_api import expect


def check_records(browser, base):
    home, city = '2021A00055915001', '2021A00055915002'
    census = dict(metrics=[[k, k, 'people'] for k in ['1','4','7','40','6','57','243']], places={
        home: ['Langley, District municipality (DM)', 'Census subdivision', 'BC', 2, 3, '00000', [132603]*7],
        city: ['Langley, City (CY)', 'Census subdivision', 'BC', 2, 3, '00000', [None]*7],
    }, flags={city: {'1':'F'}})
    report = dict(checked_at='2026-01-01T00:00:00Z',rows=[dict(tool_ids=['sameflight'],status='attention',
        reasons=['Example check failed'],workflow='pages.yml',workflow_url='https://example.org/untrusted')])
    for width in (360, 1280):
        page=browser.new_page(viewport={'width':width,'height':900})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/census-lens/data/edition.json',lambda r:r.fulfill(json=census))
        page.route('**/broadbandatlas/data/places.json',lambda r:r.fulfill(json=[['Langley','BC',49,-122]]))
        market='Vancouver, Census metropolitan area (CMA)'
        page.route('**/housing-pulse/data/edition.json',lambda r:r.fulfill(json={'series':{'Average asking rent':{'Apartment - 2 bedrooms':{market:{}}}}}))
        page.route('https://raw.githubusercontent.com/**',lambda r:r.fulfill(json=report,headers={'Access-Control-Allow-Origin':'*'}))
        page.goto(base+'/places/')
        expect(page.locator('#name')).to_contain_text('District')
        expect(page.locator('#links a[href*="lat=49"]')).to_have_count(1)
        expect(page.locator('#links a[href*="market=Vancouver"]')).to_have_count(1)
        page.get_by_role('button',name='Langley City').click()
        expect(page.locator('#facts')).to_contain_text('— [F]')
        page.reload()
        expect(page.locator('#place')).to_have_value(city)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.fill('#query','xyz-not-a-place')
        expect(page.locator('#file')).to_be_hidden()
        page.goto(base+'/sources/?tool=sameflight')
        expect(page.locator('#records')).to_contain_text('CTA export retrieved')
        page.click('#load')
        expect(page.locator('#checked')).to_contain_text('Report observed')
        page.select_option('#filter','attention')
        expect(page.locator('#records')).to_contain_text('Example check failed')
        assert not page.locator('#records a[href*="example.org"]').count()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors,errors
        page.close()
