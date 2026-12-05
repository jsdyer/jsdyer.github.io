"""Check both coast clocks, shared links, keyboard controls and the static reading."""
from urllib.parse import urlsplit, parse_qs


def check_orion(browser, url):
    base=url+'/connections/orion/'
    for width in (320,1200):
        p=browser.new_page(viewport=dict(width=width,height=900))
        p.goto(base)
        p.wait_for_selector('#or-time')
        assert '2.2° below' in p.inner_text('#comparison-answer')
        assert '34.0° above' in p.inner_text('#comparison-answer')
        def times():
            urls=[urlsplit(a.get_attribute('href')) for a in p.locator('#or-panels article a').all()]
            assert [u.path for u in urls]==['/skygeometry/','/nightfinder/']*2
            return [parse_qs(u.fragment)['at'][0] for u in urls]
        assert times()==['2026-12-21T02:00:00Z']*4
        p.click('[data-mode=clock]')
        assert times()[2:] == ['2026-12-20T23:00:00Z']*2
        assert '8.0° above' in p.inner_text('#comparison-answer')
        p.click('[data-i="60"]')
        p.locator('#or-time').press('ArrowRight')
        shared=p.locator('#or-link').get_attribute('href')
        p.goto(shared)
        p.reload()
        assert p.input_value('#or-time')=='61'
        assert times()[0]=='2026-12-21T07:06:00Z'
        p.click('[data-mode=instant]')
        p.locator('#or-time').press('End')
        assert times()==['2026-12-21T10:00:00Z']*4
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        p.close()
    p=browser.new_page(java_script_enabled=False)
    p.goto(base)
    assert '2.2° below' in p.inner_text('#or-panels')
    assert p.locator('#or-controls').is_hidden()
    p.close()
