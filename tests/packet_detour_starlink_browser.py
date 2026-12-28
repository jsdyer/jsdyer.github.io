"""Exercise the source-backed Starlink comparison from Packet Detour's main entry."""


def check_starlink(browser, base):
    context = browser.new_context(viewport={'width': 360, 'height': 800})
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base + '/packet-detour/')
    assert page.locator('#terminal-text').bounding_box()['y'] < 340
    assert page.locator('#terminal-form button[type=submit]').bounding_box()['y'] < 520
    assert not page.locator('.command').first.is_visible()
    assert 'K-root answered at hop 13' in page.inner_text('#reading')
    assert page.inner_text('#silent') == '4'
    assert page.locator('#hop-table thead th:visible').count() == 3
    page.get_by_text('Run my own trace', exact=False).click()
    assert page.locator('.command code').all_inner_texts() == [
        'tracert -d 193.0.14.129', 'traceroute -n 193.0.14.129']
    page.fill('#terminal-text', 'tracert -d 193.0.14.129')
    page.locator('#terminal-form button[type=submit]').click()
    assert 'numbered lines' in page.inner_text('#terminal-error')
    page.locator('.worked summary').click()
    page.locator('#try-trace').click()
    assert page.inner_text('#final-rtt') == '12 ms'
    assert page.input_value('#terminal-text').startswith('tracert')
    assert page.locator('#personal-comparison').is_hidden()
    page.fill('#terminal-text', '1 * * *\n2 193.0.14.129 14 ms 11 ms 12 ms')
    page.locator('#terminal-form button[type=submit]').click()
    assert page.locator('#comparison-times li').count() == 6
    assert '12 ms' in page.inner_text('.own-time')
    assert '193.0.14.129' not in page.url
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.fill('#terminal-text', '1 192.0.2.1 4 ms\n2 * * *')
    page.locator('#terminal-form button[type=submit]').click()
    assert page.locator('#personal-comparison').is_hidden()
    assert page.inner_text('#final-rtt') == 'Unknown'
    assert 'cannot confirm' in page.inner_text('#reading')
    page.locator('#terminal-text').evaluate('''el => {
        el.value = '1 192.0.2.1 4 ms'
        el.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertFromPaste'}))
    }''')
    assert page.inner_text('#final-rtt') == '4 ms'
    assert '192.0.2.1' not in page.url
    page.get_by_role('link', name='Compare Canadian Starlink routes to K-root').click()
    download = page.get_by_role('link', name='Download the aggregate observations (JSON)')
    window_data = page.request.get(download.evaluate('(a) => a.href')).json()['windows']
    total_traces = sum(day['traces'] for day in window_data)
    total_groups = sum(len(day['groups']) for day in window_data)
    status = page.locator('#group-status')
    assert status.inner_text() == f'{total_traces} traces in {total_groups} groups.'
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert page.locator('.group-table').evaluate('(t) => t.clientWidth > t.parentElement.clientWidth')
    day = window_data[-1]
    group = next(group for group in day['groups'] if group['outside_asn'])
    page.get_by_label('Date (UTC)', exact=True).select_option(day['day'])
    page.get_by_label('Outside network', exact=True).select_option(str(group['outside_asn']))
    page.get_by_label('Evidence', exact=True).select_option(group['evidence'])
    page.reload()
    visible = page.locator('#route-groups tr:visible')
    assert visible.count() == 1
    assert visible.get_attribute('data-traces') == str(group['traces'])
    assert visible.get_attribute('data-day') == day['day']
    assert visible.get_attribute('data-network') == str(group['outside_asn'])
    assert visible.get_attribute('data-evidence') == group['evidence']
    page.get_by_role('button', name='Clear filters').click()
    assert visible.count() == total_groups and '?' not in page.url
    assert page.locator('.windows a').count() == len(window_data)
    page.locator('summary', has_text='Probe counts and network breakdown').click()
    page.get_by_role('link', name=f'Inspect the {day["day"]} groups').click()
    assert page.get_by_label('Date (UTC)', exact=True).input_value() == day['day']
    assert page.get_by_label('Outside network', exact=True).input_value()
    assert not errors, errors
    context.close()

    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(base + '/packet-detour/canadian-starlink-routes/')
    assert page.locator('#route-groups tr:visible').count() == total_groups
    assert not page.locator('#route-filters').is_visible()
    context.close()
