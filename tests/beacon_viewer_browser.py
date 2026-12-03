"""The shared light works as a miniature and a full page, without real writes."""


def check_beacon_viewer(browser, base):
    page = browser.new_page(viewport={'width': 250, 'height': 250}, reduced_motion='reduce')
    errors, requests = [], []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    design = dict(name='The lantern at the very end of the long wharf',
                  keeper='Morgan & Robin', scene='pacific', sky='night', tower='stripe',
                  paint='gold', lamp='violet', extra='whale', times=[5, 5, 10, 30])
    public_id = 'a' * 32

    def read(route):
        assert route.request.method == 'GET'
        requests.append(route.request.url)
        found = requests[-1].endswith('/' + public_id)
        route.fulfill(status=200 if found else 404,
                      headers={'Access-Control-Allow-Origin': '*'},
                      json={'design': design} if found else {'error': 'Unknown light'})

    page.route('**/lights/*', read)
    url = base + '/v2/beacons/light/?id='
    try:
        page.goto(url + public_id)
        page.wait_for_selector('#card')
        assert 'noindex' in page.locator('meta[name=robots]').get_attribute('content')
        assert page.evaluate('document.documentElement.scrollWidth <= 250 && document.documentElement.scrollHeight <= 250')
        assert page.locator('#scene path').count() > 2
        assert page.locator('#play').inner_text() == 'Play'
        assert page.locator('#state').inner_text().startswith('Lit')
        slider = page.locator('#position')
        for t, state in ((5, 'Dark'), (10, 'Lit'), (20, 'Dark')):
            slider.evaluate("(el,n)=>{el.value=n;el.dispatchEvent(new Event('input'))}", t)
            assert page.locator('#state').inner_text().startswith(state)
            assert page.locator("[data-beacon-light]").get_attribute("visibility") == ("visible" if state == "Lit" else "hidden")
        page.locator('#play').press('Enter')
        assert page.locator('#play').inner_text() == 'Pause'
        assert page.locator('#details').inner_text() == 'CoolCode Coast'
        page.locator('#details').click()
        assert page.locator('dialog').is_visible()
        assert page.locator('#play').inner_text() == 'Play'
        assert page.locator('#full-name').inner_text() == design['name']
        assert design['keeper'] in page.locator('#keeper').inner_text()
        assert '0.5 s lit, 0.5 s dark, 1 s lit, 3 s dark' in page.locator('#pattern').inner_text()
        page.keyboard.press('Escape')
        assert page.locator('#copy').evaluate('a=>a.href') == base + '/v2/beacons/?copy=' + public_id
        page.set_viewport_size({'width': 1200, 'height': 900})
        assert page.locator('#summary').is_visible()
        assert page.locator('header .label').text_content() == 'CoolCode Coast'
        assert page.locator('#name').text_content() == design['name']
        assert page.locator('#byline').is_visible()
        page.goto(url + 'invalid')
        page.get_by_text('Use the complete link', exact=False).wait_for()
        assert len(requests) == 1
        page.goto(url + 'b' * 32)
        page.get_by_text('This lighthouse could not be opened', exact=False).wait_for()
        assert len(requests) == 2 and not errors, (requests, errors)
    finally:
        page.close()
