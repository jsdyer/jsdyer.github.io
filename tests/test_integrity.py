import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from data_integrity import SPECTRUM_KINDS, EXPLORER, ATLAS, DATASETS, PROPERTY, cross_checks, review_reason
from refresh_dates import refresh, observation, probe_states, check_summary
from save_refresh_history import save


def pair():
    regions = {str(i): 10 for i in range(13)}
    info = dict(sourceRows=131, mappedRows=130, regions=regions, withTx=128, receiveOnly=2,
                withoutFrequency=0, excludedByReason={"noStationDetails": 1}, csvSha256="a"*64,
                extractDate="2026-01-01", recoveredRows=4)
    return {
        EXPLORER: dict(edition="2026-01-01", assignment_count=128, source_rows=131,
                       skipped={"receive only": 2, "no station details": 1},
                       tx_by_region={**regions, "2": 8}, csv_sha256="a"*64, recovered_width=4),
        ATLAS: dict(imports={k: info.copy() for k in SPECTRUM_KINDS},
                    shards=[dict(kind=k, province=r, count=10)
                            for k in sorted(SPECTRUM_KINDS) for r in regions])
    }


class IntegrityTests(unittest.TestCase):
    def test_new_date_cannot_hide_a_broken_count(self):
        for value in (None, "123", -1, True, []):
            p = dict(label="Records", url="test", path=["date"], value="2025", count=123,
                     count_at={"path": ["rows"]})
            tools = [{"id": "city", "data_info": {"probes": [p]}}]
            before, problems = probe_states(tools), {}
            warnings = refresh(tools, lambda _: dict(date="2026", rows=value), problems)
            self.assertEqual(len(warnings), 1)
            self.assertEqual((p["value"], p["count"], p["unavailable"]), ("2025", 123, True))
            report = observation(before, probe_states(tools), problems)
            self.assertIn("invalid published count", report["details"][0]["review"])
            self.assertEqual(refresh(tools, lambda _: dict(date="2026", rows=0)), [])
            self.assertEqual((p["value"], p["count"]), ("2026", 0))
            self.assertNotIn("unavailable", p)

    def test_equal_totals_can_mask_a_repeated_region_or_another_file(self):
        m = pair()
        self.assertEqual(cross_checks(m), {})
        m[ATLAS]["shards"][-1] = m[ATLAS]["shards"][-2]
        self.assertEqual(set(cross_checks(m)), {ATLAS})
        m = pair()
        m[EXPLORER]["csv_sha256"] = "b" * 64
        self.assertEqual(set(cross_checks(m)), {EXPLORER, ATLAS})
        m[EXPLORER]["edition"] = "2026-02-01"
        self.assertEqual(cross_checks(m), {})
        m[EXPLORER]["assignment_count"] += 1
        self.assertEqual(set(cross_checks(m)), {EXPLORER})

    def test_atlas_requires_every_source_and_every_region(self):
        for kind in SPECTRUM_KINDS:
            good = pair()[ATLAS]
            good["imports"].pop(kind)
            good["shards"] = [s for s in good["shards"] if s["kind"] != kind]
            self.assertIn(ATLAS, cross_checks({ATLAS: good}))
            bad = pair()
            bad[ATLAS]["imports"][kind]["mappedRows"] += 1
            self.assertIn(ATLAS, cross_checks(bad))

    def test_disagreement_retains_only_affected_probes(self):
        documents = {**pair(), "other": {"count": 23}}
        documents[EXPLORER]["recovered_width"] = 3
        tools = [dict(id=key, data_info={"probes": [dict(url=key, label="Year",
                 path=["y"], value="2024")]}) for key in documents]
        problems = {}
        warnings = refresh(tools, lambda url: dict(documents[url], y="2025"), problems)
        self.assertEqual(len(warnings), 2)
        self.assertEqual([x["data_info"]["probes"][0]["value"] for x in tools], ["2024", "2024", "2025"])
        self.assertIn("conflicting ISED", problems[ATLAS, 0])

    def test_dataset_resource_and_property_bookkeeping(self):
        prop = dict(count=13, reconciliation=dict(input_rows=12, sales=2, housing=9, provincial=1,
                    retained_unlisted=1, output_rows=13))
        catalogue = dict(count=500, checks=dict(resourceRows=6, metadataOnly=2, webLinks=4,
                         sourceRows=500, portal=dict(shared=499, live=501, liveOnly=2, exportOnly=1)))
        documents = {DATASETS: catalogue, PROPERTY: prop}
        self.assertEqual(cross_checks(documents), {})
        prop["reconciliation"]["retained_unlisted"] = False
        catalogue["checks"]["metadataOnly"] = 0
        self.assertEqual(set(cross_checks(documents)), set(documents))

    def test_loss_and_reversal_are_review_prompts_not_failures(self):
        def flag(values, tool="library", label="Date"):
            return review_reason(dict(tool=tool, label=label, fields=values, status="changed"))
        self.assertIsNone(flag(dict(count=[1, 2])))
        self.assertIsNone(flag(dict(count=[1000, 801])))
        self.assertIn("20%", flag(dict(count=[1000, 800])))
        self.assertIn("zero", flag(dict(count=[1, 0])))
        self.assertIsNone(flag(dict(count=[1000, 400]), "translink", "Fleet captured"))
        self.assertIsNone(flag(dict(count=[15, 0]), "powerreturn", "Source check"))
        self.assertIn("backwards", flag(dict(date=["2021–2025", "2022–2024"])))
        self.assertIsNone(flag(dict(date=["2021–2025", "2020–2025"])))
        self.assertIsNone(flag(dict(date=["2024-11", "2024"])))
        before = {("library", 0): ("Date", "2025", 100, None, False)}
        after = {("library", 0): ("Date", "2026", 79, None, False)}
        self.assertIn("Data changes to review", check_summary(before, after, []))

    def test_hourly_forecast_volume_is_activity_but_missing_data_still_matters(self):
        def flag(label, new, **fields):
            return review_reason(dict(tool="transitreceipt", label=label, fields=dict(count=[41, new], **fields)))
        for label in ("Portland arrival forecasts sampled", "Helsinki departure forecasts sampled",
                      "Stockholm departure forecasts sampled", "Uppsala departure forecasts sampled"):
            self.assertIsNone(flag(label, 5))
            self.assertIn("zero", flag(label, 0))
            self.assertIn("disappeared", flag(label, None))
            self.assertIn("backwards", flag(label, 5, date=["2026-12-20", "2026-12-19"]))
        self.assertIn("20%", flag("Sources checked", 5))

    def test_annotate_old_runs_without_rewriting_values(self):
        with TemporaryDirectory() as td:
            path = Path(td) / "refresh-history.json"
            row = dict(tool="datasetexplorer", label="Generated", fields={"count": [48518, 20833]}, status="changed")
            old = dict(run_id="1", attempt=1, checked_at="2026-12-10T10:00:00Z", details=[row])
            path.write_text(json.dumps(dict(version=1, runs=[old])))
            save(path, dict(old, run_id="2", details=[]))
            restored = json.loads(path.read_text())["runs"][1]
            self.assertIn("20%", restored["details"][0].pop("review"))
            self.assertEqual(restored, old)
