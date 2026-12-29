from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import render_checks as rc

NOW = datetime(2026, 12, 18, 18, tzinfo=timezone.utc)
SCREEN = {'360': 'pass', '1280': 'pass'}
TOOL = dict(access='browser', hosting='project', id='demo', url='/demo/')


class RenderChecks(unittest.TestCase):
    @patch.object(rc, 'browser_results')
    def test_entire_catalogue_rotates_even_when_a_route_fails(self, launch):
        tools = json.loads((rc.ROOT / 'data/tools.json').read_text())
        expected = {t['id'] for t in tools if t['access'] == 'browser' and t['hosting'] != 'external'}
        queue = []
        def browser(selected):
            queue.extend(selected)
            self.assertLessEqual(len(selected), 24)
            return {slug: {'360': 'layout', '1280': 'pass'} for slug in selected}
        launch.side_effect = browser
        saved = {}
        for hour in range((len(expected) + rc.BATCH - 1) // rc.BATCH):
            saved = rc.observe(tools, saved, NOW + timedelta(hours=hour))
        self.assertCountEqual(queue[:len(expected)], expected)
        self.assertEqual(set(saved), expected)
        self.assertEqual(saved[queue[rc.BATCH]]['checked_at'], (NOW + timedelta(hours=1)).isoformat())

    @patch.object(rc, 'browser_results')
    def test_transport_rechecks_leave_room_for_unseen_routes(self, launch):
        tools = [dict(TOOL,id=f'tool{i}',url=f'/tool{i}/') for i in range(80)]
        old = {t['id']:dict(checked_at=NOW.isoformat(), screens={'360':'load','1280':'pass'})
               for t in tools[:30]}
        launch.side_effect = lambda selected:{k:SCREEN for k in selected}
        saved = rc.observe(tools,old,NOW+timedelta(hours=1))
        selected = launch.call_args.args[0]
        self.assertEqual(len(set(selected)),24)
        self.assertEqual(len(set(selected) & set(old)),4)
        self.assertEqual(len(saved),50)
        self.assertEqual(sum(v['screens']==SCREEN for v in saved.values()),24)

    @patch.object(rc, 'browser_results')
    def test_revisit_layout_and_startup_alerts_without_stealing_first_sweep_or_transport_slots(self, launch):
        tools = [dict(TOOL,id=f'tool{i:02}',url=f'/tool{i:02}/') for i in range(40)]
        old = {t['id']:dict(checked_at=(NOW-timedelta(days=1)).isoformat(), screens=SCREEN)
               for t in tools}
        for i, code in enumerate(['task']+['layout']*4+['timeout']):
            old[f'tool{30+i}'] = dict(checked_at=(NOW-timedelta(hours=2)).isoformat(),
                                       screens={'360':code,'1280':'pass'})
        old['tool36'] = dict(checked_at=NOW.isoformat(),screens={'360':'layout','1280':'pass'})
        launch.side_effect = lambda selected: {slug: SCREEN for slug in selected}
        result = rc.observe(tools,old,NOW)
        chosen = launch.call_args.args[0]
        self.assertEqual(chosen[:4], ['tool35','tool30','tool31','tool32'])
        self.assertEqual(chosen[4:], [t['id'] for t in tools[:20]])
        self.assertEqual(result['tool30']['screens'], SCREEN)
        self.assertEqual(result['tool33']['screens']['360'], 'layout')
        self.assertEqual(result['tool36']['screens']['360'], 'layout')

    @patch.object(rc, 'browser_results')
    def test_selection_skips_private_paths_untrusted_hosts_and_installers(self, launch):
        for changes in ({'access':'install'}, {'hosting':'external'}, {'url':'/demo/?private=1'},
                        {'id':'..','url':'/../'}, {'url':'https://coolcode.ca.example/demo/'},
                        {'url':'//elsewhere/demo/'}, {'url':'https://coolcode.ca@elsewhere/demo/'}):
            self.assertEqual(rc.observe([{**TOOL, **changes}], None, NOW), {})
        launch.assert_not_called()

    @patch.object(rc, 'browser_results', side_effect=OSError('secret'))
    def test_no_false_refresh_or_old_notes_on_runner_failure(self, launch):
        before = NOW - timedelta(hours=11)
        old = dict(demo={'checked_at':before.isoformat(), 'screens':SCREEN, 'detail':'private text'})
        result = rc.observe([TOOL], old, NOW)
        self.assertEqual(result['demo']['checked_at'], before.isoformat())
        self.assertNotIn('private', str(result))
        self.assertNotIn('secret', str(result))
        for changes in ({'checked_at':'not a date'}, {'screens':{'360':'pass'}}, {'checked_at':(NOW+timedelta(hours=1)).isoformat()}):
            self.assertEqual(rc.observe([TOOL], {'demo':{**old['demo'], **changes}}, NOW), {})

    @patch.object(rc.shutil, 'which', return_value='/bin/chrome')
    @patch.object(rc, 'command')
    def test_bounded_child_and_interruption_checkpoint(self, command, _):
        partial = {'demo':{'360':'layout', '1280':'unavailable'}}
        def task(args, directory, env, timeout):
            self.assertLessEqual(timeout, 105)
            self.assertEqual(directory, env['HOME'])
            self.assertFalse({'GH_TOKEN','GITHUB_TOKEN','GITHUB_ENV','HTTPS_PROXY'} & env.keys())
            if '--output' in args:
                rc.save_progress(Path(args[args.index('--output') + 1]), partial)
                raise subprocess.TimeoutExpired(args, timeout)
            return 0
        command.side_effect = task
        with patch.dict(os.environ, GH_TOKEN='secret', GITHUB_ENV='secret'):
            results = rc.browser_results(['demo','other'])
        self.assertEqual(results, partial)
        for malformed in ({'360':'secret','1280':'pass'}, {'360':'pass'}, {'360':'pass','1280':'pass','extra':'private'}):
            partial['demo'] = malformed
            with self.assertRaises(ValueError):
                rc.browser_results(['demo'])
        partial['demo'] = SCREEN
        with self.assertRaises(ValueError):
            rc.browser_results(['other'])

    def test_requests_never_leave_the_public_site(self):
        route = 'https://coolcode.ca/demo/'
        for url, kind, method, ok in (
                (route, 'document', 'GET', True),
                (route+'data.json', 'fetch', 'GET', True),
                (route+'app.js', 'script', 'GET', True),
                (route, 'document', 'POST', False),
                (route+'file', 'document', 'GET', False),
                ('https://other.example/', 'fetch', 'GET', False),
                ('https://coolcode.ca@other.example/', 'script', 'GET', False),
                ('https://coolcode.ca/api/example', 'xhr', 'GET', False),
                ('https://coolcode.ca/admin/', 'fetch', 'GET', False),
                ('https://coolcode.ca/%6detrics/a', 'fetch', 'GET', False),
                ('https://coolcode.ca/cdn-cgi/a', 'script', 'GET', False),
                (route+'film.mp4', 'media', 'GET', False)):
            req = SimpleNamespace(url=url, method=method, resource_type=kind)
            self.assertEqual(rc.allowed(req, route), ok)


class RenderSamples(unittest.IsolatedAsyncioTestCase):
    async def test_redirect_layout_empty_content_and_startup_faults(self):
        browser, context, page, session = (MagicMock() for _ in range(4))
        browser.new_context = AsyncMock(return_value=context)
        for name in ('add_init_script', 'route', 'route_web_socket', 'close'):
            setattr(context, name, AsyncMock())
        context.new_page = AsyncMock(return_value=page)
        context.new_cdp_session = AsyncMock(return_value=session)
        page.url = 'https://coolcode.ca/demo/'
        page.wait_for_timeout = AsyncMock()
        page.evaluate = AsyncMock(return_value={'content':True, 'width':True})
        page.goto = AsyncMock(return_value=SimpleNamespace(status=200))
        session.send = AsyncMock()
        self.assertEqual(await rc.screen(browser, 'demo', 360), 'pass')
        self.assertEqual(browser.new_context.call_args.kwargs['service_workers'], 'block')
        self.assertTrue(browser.new_context.call_args.kwargs['user_agent'].startswith('CoolCodeCheck/1.0 '))
        self.assertEqual(browser.new_context.call_args.kwargs['extra_http_headers']['Sec-GPC'], '1')
        context.close.assert_awaited_once()
        page.wait_for_timeout.assert_awaited_once_with(400)
        page.evaluate.side_effect = [{'content':False, 'width':True}, {'content':True, 'width':True}]
        self.assertEqual(await rc.screen(browser, 'demo', 1280), 'pass')
        page.wait_for_timeout.assert_awaited_with(300)
        page.evaluate.side_effect = None
        page.evaluate.return_value['width'] = False
        self.assertEqual(await rc.screen(browser, 'demo', 360), 'layout')
        page.evaluate.return_value['content'] = False
        self.assertEqual(await rc.screen(browser, 'demo', 360), 'task')
        page.evaluate.return_value = {'content':True, 'width':True}
        async def redirect(*args, **kwargs):
            await session.on.call_args.args[1]({'requestId':'123', 'resourceType':'Script',
                                               'responseStatusCode':302})
            return SimpleNamespace(status=200)
        page.goto.side_effect = redirect
        self.assertEqual(await rc.screen(browser, 'demo', 1280), 'load')
        session.send.assert_awaited_with('Fetch.failRequest', {'requestId':'123', 'errorReason':'BlockedByClient'})
        async def startup_error(*args, **kwargs):
            page.on.call_args.args[1](RuntimeError('untrusted message'))
            return SimpleNamespace(status=200)
        page.goto.side_effect = startup_error
        self.assertEqual(await rc.screen(browser, 'demo', 1280), 'task')

    async def test_one_retry_remains_distinct_from_first_try_success(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(rc,'screen',
                side_effect=['load','pass','layout']) as screen:
            results = await rc.sample(None, ['demo'], Path(temp)/'screens.json')
            self.assertEqual(screen.await_count,3)
            self.assertEqual(results['demo'],{'360':'retry','1280':'layout'})

    async def test_bad_screen_does_not_erase_another_observation(self):
        async def screen(browser, slug, width):
            if slug == 'demo' and width == 360:
                raise TimeoutError('private diagnostic')
            return 'pass'
        with tempfile.TemporaryDirectory() as temp, patch.object(rc, 'screen', screen):
            path = Path(temp) / 'out.json'
            results = await rc.sample(None, ['demo', 'other'], path)
            self.assertEqual(json.loads(path.read_text()), results)
            self.assertEqual(results, {'demo':{'360':'timeout','1280':'pass'},'other':SCREEN})


if __name__ == '__main__':
    unittest.main()
