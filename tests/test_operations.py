import json
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from sync_operations import outputs, sync
from check_integration import check_built, manual_source_receipt, receipt_source, verify_source_receipt
from check_refresh_coverage import review_coverage


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.tools = json.loads((ROOT / 'data/tools.json').read_text())
        self.registry = json.loads((ROOT / 'data/operations/repositories.json').read_text())
        self.overrides = json.loads((ROOT / 'data/operations/freshness.json').read_text())

    def test_project_snapshot_requires_review_or_scheduled_freshness(self):
        tool = {'id': 'example', 'source': 'https://github.com/jsdyer/example',
                'hosting': 'project', 'data_info': {'mode': 'snapshot'}}
        target = {'repo': 'jsdyer/example', 'workflow': 'refresh.yml'}
        with self.assertRaisesRegex(ValueError, 'Unreviewed: example'):
            review_coverage([tool], [target], {})
        decisions = {'example': {'status': 'unscheduled', 'reason': 'Source issues recurring editions.'}}
        self.assertEqual(review_coverage([tool], [target], decisions),
                         {'example': 'Source issues recurring editions.'})
        target['freshness'] = [{'url': 'https://coolcode.ca/example/data/status.json'}]
        with self.assertRaisesRegex(ValueError, 'Remove obsolete reviews: example'):
            review_coverage([tool], [target], decisions)
        self.assertEqual(review_coverage([tool], [target], {}), {})

    def test_sky_geometry_uses_local_calculations_without_a_target_refresh(self):
        tool = next(item for item in self.tools if item['id'] == 'skygeometry')
        self.assertEqual(tool['data_info']['mode'], 'local')
        self.assertFalse(tool['data_info'].get('probes'))
        repo = 'jsdyer/skygeometry'
        entry = next(item for item in self.registry if item['repo'] == repo)
        self.assertEqual(entry['workflows'], [])
        self.assertEqual(entry['guarded_paths'], [])
        self.assertFalse(any(key.startswith(repo + '/') for key in self.overrides))
        highlights = json.loads((ROOT / 'data/finder-highlights.json').read_text())
        links = [item['href'] for item in highlights if item['href'].startswith(tool['url'])]
        self.assertIn('/skygeometry/#demo=orion', links)
        self.assertFalse(any('view=variables' in link for link in links))

    def test_committed_outputs_are_current(self):
        sync(ROOT, check=True)

    def test_scheduled_data_workflows_have_published_timestamp_checks(self):
        # The six non-data jobs are explained in services/refresh-watchdog/README.md.
        workflow_only = {
            'jsdyer/atlanticdial/station-schedules.yml',
            'jsdyer/donairafterdark/watch.yml',
            'jsdyer/jsdyer.github.io/canada-probes.yml',
            'jsdyer/jsdyer.github.io/catalogue-audit.yml',
            'jsdyer/jsdyer.github.io/service-monitor.yml',
            'jsdyer/radarscenes/earthdata-expiry.yml',
        }
        generated = outputs(ROOT, self.tools, self.registry, self.overrides)
        targets = json.loads(generated['services/refresh-watchdog/targets.json'])['targets']
        missing = {f"{t['repo']}/{t['workflow']}" for t in targets if not t.get('freshness')}
        self.assertEqual(missing, workflow_only,
                         'Add reviewed published timestamp probes for new data workflows.')

    def test_hourly_transit_checks_keep_daily_samples_separate(self):
        registry = outputs(ROOT, self.tools, self.registry, self.overrides)
        targets = json.loads(registry['services/refresh-watchdog/targets.json'])['targets']
        transit = next(item for item in targets if item['repo'] == 'jsdyer/transitreceipt'
                       and item['workflow'] == 'pages.yml')
        probes = {p['url'].split('/data/')[-1]: p for p in transit['freshness']}
        # A close retry can reuse the last forecast or position check for 45 minutes.
        # Only the daily products can predate a collection by up to one day.
        self.assertEqual({key: p['cache_max_age_seconds'] for key, p in probes.items()
                          if 'cache_max_age_seconds' in p},
                         {'world/portland.json': 2700, 'world/helsinki.json': 2700,
                          'signals-status.json': 2700, 'world/boards.json': 2700,
                          'world/sweden.json': 86400, 'world/stockholm.json': 86400,
                          'world/performance.json': 86400,
                          'schedule-status.json': 86400})
        # A failed attempt must not make a retained forecast appear fresher.
        self.assertEqual(probes['world/sweden.json']['json_path'], ['sample', 'checkedAt'])
        self.assertEqual(probes['world/sweden.json']['max_age_seconds'], 42 * 3600)
        # No service can be a valid result. Probe collection cadence; Admin
        # reads each product's status independently of saved forecasts.
        for city, hours in [('portland', 4), ('helsinki', 4), ('stockholm', 42)]:
            probe = probes[f'world/{city}.json']
            self.assertEqual(probe['json_path'], ['checkedAt'])
            self.assertEqual(probe['max_age_seconds'], hours * 3600)
        self.assertEqual(probes['signals-status.json']['max_age_seconds'], 4 * 3600)
        self.assertEqual(probes['signals-status.json']['json_path'], ['checkedAt'])
        boards = [p for p in transit['freshness'] if p['url'].endswith('/boards.json')]
        self.assertEqual({tuple(p['json_path']) for p in boards},
                         {('paris', 'checkedAt'), ('sweden', 'checkedAt')})
        self.assertTrue(all(p['max_age_seconds'] == 4 * 3600 and
                            p['cache_max_age_seconds'] == 2700 for p in boards))
        self.assertIn('Check Paris and Gothenburg departures', transit['collection_steps'])
        self.assertIn('Check Auckland, Prague, Washington, NSW, São Paulo and Montevideo position reports',
                      transit['collection_steps'])
        self.assertIn('Compare Portland, Helsinki and Stockholm forecasts with schedules',
                      transit['collection_steps'])

    def test_new_repository_cannot_be_forgotten(self):
        self.tools.append({'id': 'another-real-tool', 'source': 'https://github.com/jsdyer/another-real-tool'})
        with self.assertRaisesRegex(ValueError, 'Repository coverage'):
            outputs(ROOT, self.tools, self.registry, self.overrides)

    def test_new_tool_flows_to_worker_and_watchdog_from_one_registration(self):
        self.tools.append({'id': 'another-real-tool', 'source': 'https://github.com/jsdyer/another-real-tool'})
        self.registry.append({'repo': 'jsdyer/another-real-tool', 'branch': 'main',
                              'workflows': [{'workflow': 'collect.yml', 'crons': ['17 * * * *'], 'inputs': {}}],
                              'guarded_paths': ['.github/workflows/collect.yml', '.github/workflows/schedule-guard.yml']})
        result = outputs(ROOT, self.tools, self.registry, self.overrides)
        self.assertIn('"another-real-tool"', result['services/cloudflare-visitor/worker.js'])
        targets = json.loads(result['services/refresh-watchdog/targets.json'])['targets']
        self.assertTrue(any(t['repo'] == 'jsdyer/another-real-tool' for t in targets))

    def test_removed_workflow_cannot_leave_stale_freshness_or_guard(self):
        item = next(r for r in self.registry if r['repo'] == 'jsdyer/translink')
        item['workflows'] = []
        item['guarded_paths'] = []
        with self.assertRaisesRegex(ValueError, 'Orphaned'):
            outputs(ROOT, self.tools, self.registry, self.overrides)

    def test_guard_must_cover_every_scheduled_workflow(self):
        item = next(r for r in self.registry if r['workflows'])
        item['guarded_paths'] = ['.github/workflows/schedule-guard.yml']
        with self.assertRaisesRegex(ValueError, 'guard allowlist'):
            outputs(ROOT, self.tools, self.registry, self.overrides)

    def test_removed_workflow_cannot_remain_in_guard(self):
        item = next(r for r in self.registry if r['workflows'])
        item['workflows'] = []
        with self.assertRaisesRegex(ValueError, 'guard allowlist'):
            outputs(ROOT, self.tools, self.registry, self.overrides)

    def test_overrides_cannot_redirect_dispatch(self):
        key = next(iter(self.overrides))
        self.overrides[key]['repo'] = 'another-owner/repo'
        with self.assertRaisesRegex(ValueError, 'Unsupported'):
            outputs(ROOT, self.tools, self.registry, self.overrides)


class BuiltIntegrationTests(unittest.TestCase):
    def test_built_routes_and_public_catalogue_include_new_tool(self):
        from catalogue_api import write_catalogue_api
        tool = {'id': 'new-tool', 'title': 'New tool', 'access': 'browser',
                'description': 'Try the tool.', 'tags': ['example'], 'category': 'projects',
                'hosting': 'project', 'url': '/new-tool/', 'source': 'https://github.com/jsdyer/new-tool'}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'dist/assets').mkdir(parents=True)
            (root / 'dist/sitemap.xml').write_text('<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap><loc>https://coolcode.ca/sitemap-pages.xml</loc></sitemap></sitemapindex>')
            sitemap = root / 'dist/sitemap-pages.xml'
            sitemap.write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://coolcode.ca/new-tool/</loc></url><url><loc>https://coolcode.ca/api/</loc></url></urlset>')
            write_catalogue_api(root / 'dist', [{'id': 'projects', 'title': 'Projects'}], [tool])
            (root / 'dist/api/index.html').write_text('<title>Catalogue API</title><script src="/assets/tool-finder.js"></script>')
            shared = root / 'services/catalogue-mcp/search.mjs'
            shared.parent.mkdir(parents=True)
            shared.write_text('export function search() {}')
            published = root / 'dist/api/search.mjs'
            published.write_bytes(shared.read_bytes())
            catalog = root / 'dist/assets/tool-catalog.json'
            catalog.write_text(json.dumps([tool]))
            check_built(root, [tool])
            published.write_text('// stale')
            with self.assertRaisesRegex(ValueError, 'catalogue search differs'):
                check_built(root, [tool])
            published.write_bytes(shared.read_bytes())
            catalog.write_text('[]')
            with self.assertRaisesRegex(ValueError, 'catalogue differs'):
                check_built(root, [tool])
            catalog.write_text(json.dumps([tool]))
            sitemap.write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>')
            with self.assertRaisesRegex(ValueError, 'missing public tool routes'):
                check_built(root, [tool])


class DeploymentReceiptTests(unittest.TestCase):
    def test_dashboard_final_newline_variation_is_explicit_and_narrow(self):
        code = b'export default {};\n'
        receipt = {'source_sha256': hashlib.sha256(code[:-1]).hexdigest(), 'source_transform': 'remove-final-newline'}
        verify_source_receipt(code, receipt)
        with self.assertRaises(ValueError):
            verify_source_receipt(b'export default {changed:true};\n', receipt)
        with self.assertRaises(ValueError):
            verify_source_receipt(code + b'\n', receipt)
        with self.assertRaises(ValueError):
            verify_source_receipt(code, {**receipt, 'source_transform': 'ignore-whitespace'})
        with self.assertRaises(ValueError):
            verify_source_receipt(code, {'source_sha256': receipt['source_sha256']})

    def test_audited_list_order_comments_and_final_newline_preserve_exact_live_hash(self):
        generated = b'// generated\nconst toolList = [\n  "alpha",\n  "beta"\n];\nexport default {};\n'
        literal = '[\n  "beta", // manually added\n  "alpha",\n]'
        for ending in (b'\n', b''):
            downloaded = b'// generated\nconst toolList = ' + literal.encode() + b';\nexport default {};' + ending
            with self.subTest(final_lf=bool(ending)):
                receipt = manual_source_receipt(generated, downloaded)
                self.assertEqual(receipt['source_sha256'], hashlib.sha256(downloaded).hexdigest())
                self.assertEqual(receipt['tool_list_literal'], literal)
                self.assertEqual(receipt['remove_final_newline'], not bool(ending))
                self.assertEqual(receipt_source(generated, receipt), downloaded)
                verify_source_receipt(generated, receipt)

    def test_recorded_list_cannot_change_membership_or_contain_executable_tokens(self):
        generated = b'const toolList = ["alpha", "beta"];\nexport default {};\n'
        bad_literals = [
            '["alpha", "alpha", "beta"]', '["alpha"]', '["alpha", "beta", "extra"]',
            '["alpha", ...otherIds]', '["alpha", getId()]', '["alpha" + "beta"]',
            '["alpha",, "beta"]', '["alpha" "beta"]', '["alpha", "beta"]; alert(1)',
            '["alpha", /* unsupported block */ "beta"]', '["alpha", // comment\u2028 "beta"]',
            '["alpha", "beta"] // trailing code', '["alpha", "\\u0062eta"]',
        ]
        for literal in bad_literals:
            with self.subTest(literal=literal), self.assertRaises(ValueError):
                manual_source_receipt(generated, b'const toolList = ' + literal.encode() + b';\nexport default {};\n')
        with self.assertRaises(ValueError):
            manual_source_receipt(generated.replace(b'"alpha", "beta"', b'"alpha", "alpha"'), generated)

    def test_recorded_list_does_not_ignore_outside_code_or_newline_changes(self):
        generated = b'const toolList = ["alpha", "beta"];\nexport default {};\n'
        downloaded = b'const toolList = ["beta", "alpha",];\nexport default {};'
        receipt = manual_source_receipt(generated, downloaded)
        for changed in (generated.replace(b'export default {};', b'export default {changed:true};'),
                        generated.replace(b';\nexport', b'; \nexport'), generated + b'\n'):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                verify_source_receipt(changed, receipt)
        with self.assertRaises(ValueError):
            manual_source_receipt(generated, downloaded.replace(b'export default {};', b'export default {changed:true};'))
        with self.assertRaises(ValueError):
            manual_source_receipt(generated, downloaded.replace(b';\nexport', b';\r\nexport'))

    def test_recorded_list_receipt_rejects_ambiguous_declarations_and_flags(self):
        generated = b'const toolList = ["alpha", "beta"];\nexport default {};\n'
        downloaded = b'const toolList = ["beta", "alpha"];\nexport default {};'
        receipt = manual_source_receipt(generated, downloaded)
        for flag in (None, 'false', 0):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                verify_source_receipt(generated, {**receipt, 'remove_final_newline': flag})
        with self.assertRaises(ValueError):
            verify_source_receipt(generated + b'const toolList = ["alpha", "beta"];\n', receipt)
        with self.assertRaises(ValueError):
            verify_source_receipt(generated, {**receipt, 'source_sha256': '0' * 64})
