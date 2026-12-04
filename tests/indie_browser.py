"""The unlisted picture club works without contacting other sites."""
def check_indie(browser, base):
    context = browser.new_context(viewport={"width":320,"height":760})
    try:
        page = context.new_page()
        external = []
        page.on('request',lambda r: external.append(r.url) if r.url.startswith('http') and not r.url.startswith(base + '/') else None)
        page.clock.set_fixed_time("2026-12-06T23:59:59Z")
        page.goto(base+'/v2/indie/?mode=classic')
        assert 'noindex' in page.locator('meta[name=robots]').get_attribute('content')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator('#sign').is_visible()
        page.clock.set_fixed_time("2026-12-07T00:00:01Z")
        page.reload()
        assert page.locator('#light').is_visible()
        page.locator('#prev').click()
        assert page.locator('#permalink').get_attribute('href') == '?walk=sign#walk'
        page.reload()
        assert page.locator('#sign').is_visible()
        page.locator('#prev').click()
        assert page.locator('#wheels').is_visible()
        page.go_back()
        assert page.locator('#sign').is_visible()
        page.locator('#current').click()
        assert page.locator('#light').is_visible()
        page.evaluate('window.print=()=>{}')
        page.locator('#sheet').click()
        page.emulate_media(media='print')
        assert not page.locator('#elsewhere').is_visible()
        assert page.locator('#light').is_visible()
        assert not external, external
        static = browser.new_page(java_script_enabled=False)
        static.goto(base+'/v2/indie/')
        assert static.locator('#assignments article:visible').count()==12
        assert static.title().startswith('The Picture Club')
        assert static.locator('#walk h2').inner_text() == 'Photo walk'
        for path in ('garden', 'postcards'):
            static.goto(base+'/v2/'+path+'/')
            static.get_by_role('link', name='The Picture Club').first.click()
            assert static.locator('h1').inner_text().replace('\n', ' ') == 'The Picture Club'
        static.close()
    finally:
        context.close()
