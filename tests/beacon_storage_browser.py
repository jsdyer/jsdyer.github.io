"""Exercise the accountless editor without creating real database records."""
import json

def check_beacon_storage(browser,base):
    context = browser.new_context(viewport={'width':320,'height':800})
    page = context.new_page()
    records = {}
    errors = []
    page.on('pageerror',lambda e:errors.append(str(e)))
    def serve(route):
        req = route.request
        headers = {'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Authorization, Content-Type',
                   'Access-Control-Allow-Methods':'POST, GET, PUT, DELETE, OPTIONS'}
        def send(data,code=200):
            route.fulfill(status=code,headers=headers,json=data)
        if req.method=='OPTIONS':return send({})
        if req.method=='POST':
            key = str(len(records)+1)*64
            ident = str(len(records)+1)*32
            records[ident] = (key, req.post_data_json['design'])
            return send(dict(id=ident,key=key),201)
        ident = req.url.split('/')[-1]
        key, design = records[ident]
        if req.headers.get('authorization') != 'Bearer '+key:
            return send({'error':'Wrong code'},403)
        if req.method=='PUT':
            records[ident]=(key,req.post_data_json['design'])
        if req.method=='DELETE':del records[ident]
        send({'design':design})
    context.route('https://coolcode-beacons.jeffdyer.workers.dev/**',serve)
    try:
        page.goto(base+'/v2/beacons/?mode=classic')
        page.fill('#name','West Wind')
        page.select_option('#extra','whale')
        page.select_option('#preset','triple')
        page.click('.island-ideas summary')
        for style,shape in [('point-prim','round'),('east-point','octagonal'),('west-point','square'),('blockhouse','square')]:
            page.click('[data-style='+style+']')
            assert page.is_checked('input[value='+shape+']')
            assert page.input_value('#name')=='West Wind'
            assert page.input_value('#preset')=='triple'
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert page.input_value('#house')=='attached'
        page.click('#add')
        page.locator('#steps input').first.fill('0.1')
        page.click('#save-light')
        assert not records
        page.locator('#steps input').first.fill('1.2')
        page.click('#save-light')
        page.wait_for_selector('#own-light')
        assert records['1'*32][1]['times'][0]==12 and len(records['1'*32][1]['times'])==8
        page.click('#show-code')
        code = page.input_value('#private-code')
        link = page.input_value('#public-link')
        assert link.endswith('?id='+'1'*32) and link in page.input_value('#embed-light')
        assert '1'*64 not in page.input_value('#embed-light') + page.url
        page.get_by_text('Save or open a design file',exact=True).click()
        with page.expect_download() as download:page.click('#export-design')
        path = download.value.path()
        assert json.loads(path.read_text())==records['1'*32][1]
        page.reload()
        page.locator('#saved-lights li button:first-child').click()
        page.wait_for_selector('#own-light')
        assert page.input_value('#name')=='West Wind'
        assert page.is_checked('input[value=square]') and page.input_value('#house')=='attached'
        page.fill('#name','East Wind')
        page.click('#save-light')
        page.get_by_text('Updated.',exact=False).first.wait_for()
        assert records['1'*32][1]['name']=='East Wind'
        assert page.input_value('#public-link')==link
        page.click('#duplicate-light')
        page.locator("#saved-lights li button:first-child").nth(1).wait_for()
        page.click('#restore-box summary')
        page.fill('#restore-code',code)
        page.click('#restore-light')
        page.wait_for_selector('#restore-box:not([open])',state='attached')
        assert page.input_value('#public-link')==link
        page.get_by_text('Remove this lighthouse',exact=True).click()
        page.once('dialog',lambda d:d.accept())
        page.click('#remove-light')
        page.wait_for_selector('#own-light',state='hidden')
        assert list(records)==['2'*32]
        legacy = dict(records['2'*32][1], name='Old light', paint='red', tower='stripe')
        del legacy['shape'], legacy['house']
        page.once('dialog',lambda d:d.accept())
        page.set_input_files('#import-design',dict(name='old.json',mimeType='application/json',
                                                   buffer=json.dumps(legacy).encode()))
        page.get_by_text("Opened a separate copy.",exact=False).first.wait_for(timeout=4000)
        assert page.input_value("#name")=="Old light"
        assert page.is_checked('input[value=classic]') and page.input_value('#house')=='cottage'
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors,errors
    finally:
        context.close()
