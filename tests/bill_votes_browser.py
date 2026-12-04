"""Exercise the joined bill and division view without contacting either publisher."""


def check_bill_votes(browser, url):
    path = url + '/connections/bill-votes/'
    rows = [
        ['C-5 · Example bill', '45-1', 'House Government Bill', 'Royal assent received',
         '2025-06-06', '2025-06-26', 10, 4, 6, 20],
        ['S-210 · Another example', '45-1', 'Senate Public Bill', 'At second reading',
         '2025-05-27', '', 121, '', '', ''],
    ]
    vote = dict(session='45-1', bill='C-5', number=34, date='2025-06-20',
                totals=[306, 31, 2], subject='Third reading', outcome='Agreed To')
    files = {
        'index.json': dict(checked_at='2026-12-04', groups=[dict(label='45-1', file='group-16.json')]),
        'group-16.json': rows,
        'status.json': dict(checked_at='2026-12-04'),
        'divisions.json': dict(votes=[
            vote, dict(vote, number=22, date='2025-06-16', subject='Second reading'),
            dict(vote, number=35, bill='S-210', date='2025-11-01', subject='Amendment'),
            dict(vote, number=36, bill='C-50'),
        ]),
    }

    def reply(route):
        route.fulfill(json=files[route.request.url.rsplit('/', 1)[-1]])

    for width in (320, 1200):
        page = browser.new_page(viewport=dict(width=width, height=800))
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.route('**/billclock/data/*', reply)
        page.route('**/voterecord/data/*', reply)
        page.goto(path)
        page.wait_for_selector('.bv-motion')
        assert '20 calendar days' in page.inner_text('#comparison-answer')
        assert '2 questions' in page.inner_text('#comparison-answer')
        assert page.locator('.bv-day').count() == 4
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('.bv-motion a').last.get_attribute('href').endswith('/45/1/34')
        page.locator('.bv-day a').first.click()
        page.get_by_text('Second reading', exact=True).wait_for()
        assert page.url.endswith('&day=2025-06-16')
        page.reload()
        page.get_by_text('Second reading', exact=True).wait_for()
        page.locator('.bv-day a').first.click()
        assert page.evaluate("document.activeElement === document.querySelector('.bv-votes h2')")
        page.get_by_text('Show all 2 votes across every date').click()
        page.wait_for_function("document.querySelectorAll('.bv-motion').length === 2")
        page.select_option('#bv-bill', '45-1/S-210')
        page.get_by_text('Amendment', exact=True).wait_for()
        assert 'No assent date' in page.inner_text('#comparison-answer')
        page.goto(path + '#session=42-1&bill=C-5')
        page.get_by_text('This bill and session have no exact match here.').wait_for()
        assert not page.locator('.bv-motion').count()
        page.locator('#bv-examples button').first.click()
        page.wait_for_selector('.bv-motion')
        page.route('**/voterecord/data/divisions.json', lambda route: route.fulfill(status=503))
        page.reload()
        page.get_by_text('The two saved files could not be compared.').wait_for()
        assert not errors, errors
        page.close()
