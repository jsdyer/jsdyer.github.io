"""No D1 connection. Fixtures include the Worker growth tests' 110-open case."""
from datetime import datetime, timezone
import json
import sqlite3
import unittest

import verify

NOW = datetime(2027, 1, 2, 1, tzinfo=timezone.utc)
DAY = "2027-01-01"
START = int(NOW.timestamp() // 60) - 60 - 1440
END = START + 1440
HOME, TOPIC, OTHER = ("a" * 16, "b" * 16, "c" * 16)


class Verify(unittest.TestCase):
    def setUp(self):
        self.db = db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE count_minutes(minute,tool,experiment,variant,type,total,screened,included,known,opened,refreshed);
            CREATE TABLE counts(day,tool,experiment,variant,type,total,screened,included,known,opened,refreshed);
            CREATE TABLE use_minutes(minute,tool,views);
            CREATE TABLE use_days(day,tool,views);
            CREATE TABLE action_reach_minutes(minute,tool,opens,measured);
            CREATE TABLE action_days(day,tool,opens,measured);
            CREATE TABLE detail_minutes(minute,tool,asn,browser,reason,nav,views);
            CREATE TABLE counter_days(day PRIMARY KEY,checked,sealed,eligible,toolShort,toolDistributed,siteShort,siteDistributed);
            CREATE TABLE counter_snapshot(id,checked,first,last,eligible,toolShort,toolDistributed,siteShort,siteDistributed,kept);
            CREATE TABLE history_state(name,first,through);
        """)
        db.executemany("INSERT INTO history_state VALUES(?,?,?)",
                       ((table, START - 4, END + 58) for table in verify.MINUTES + verify.DAILY))

    def add(self, at, tool, n, asn=1, page="", browser="Chrome", nav="navigate", reason="clear"):
        clear = int(reason == "clear") * n
        eligible = clear if nav in ("navigate", "history") else 0
        reloads = clear if nav == "reload" else 0
        self.db.execute("INSERT INTO count_minutes VALUES(?,?,?,'','pageview',?,?,?,?,?,?)",
                        (START + at, tool, page, n, n, clear, n, eligible, reloads))
        self.db.execute("INSERT INTO detail_minutes VALUES(?,?,?,?,?,?,?)",
                        (START + at, tool, asn, browser, reason, nav, n))

    def seal(self, eligible, tool_short=0, distributed=0, site_short=0, site_wave=0):
        db = self.db
        for days, minutes, cols, sums in (("counts", "count_minutes", "tool,experiment,variant,type", verify.MEASURES),
                                          ("use_days", "use_minutes", "tool", ("views",)),
                                          ("action_days", "action_reach_minutes", "tool", ("opens", "measured"))):
            fields = ",".join("sum(" + col + ")" for col in sums)
            db.execute("INSERT INTO " + days + " SELECT ?," + cols + "," + fields + " FROM " + minutes
                       + " WHERE minute>=? AND minute<? GROUP BY " + cols, (DAY, START, END))
        fields = (eligible, tool_short, distributed, site_short, site_wave)
        db.execute("INSERT INTO counter_days VALUES(?,?,1,?,?,?,?,?)", (DAY, END + 15, *fields))
        db.execute("INSERT INTO counter_snapshot VALUES(1,?,?,?,?,?,?,?,?,?)",
                   (END + 15, DAY, DAY, *fields, eligible - sum(fields[1:])))

    def check(self):
        return verify.check(self.db, NOW)

    def test_rolled_forward_and_quiet_snapshots(self):
        for i in range(25):
            for j, tool in enumerate(("namewaves", "domainsales", "atip", "site")):
                self.add(i, tool, 1, 500 + i * 5 + j, HOME if tool == "site" else "")
        self.add(25, "site", 2, 700, TOPIC)
        self.add(35, "site", 8, 701, OTHER)
        self.add(40, "site", 12, 702, HOME, nav="reload")
        self.add(40, "a", 8, 702, reason="WebDriver")
        self.seal(110, 0, 75, 8, 25)
        self.db.execute("UPDATE counter_snapshot SET checked=checked+5")
        result = self.check()
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["matchedDays"], 1)
        local = result["local"]
        self.assertEqual([local[k] for k in ("raw", "screened", "eligible", "reloads", "kept")],
                         [130, 122, 110, 12, 2])
        self.add(1450, "atip", 4)
        self.db.execute("INSERT INTO counter_days VALUES('2027-01-02',?,0,4,0,0,0,0)", (END + 45,))
        self.assertEqual(self.check()["status"], "waiting")
        self.db.execute("UPDATE counter_snapshot SET checked=?,last='2027-01-02',eligible=114,kept=6", (END + 45,))
        result = self.check()
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["today"]["kept"], 4)
        rows = self.db.execute("SELECT details FROM vps_parity").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertNotIn("today", json.loads(rows[0][0]))
        self.assertNotRegex(rows[0][0], "Chrome|atip|namewaves|asn")
        self.db.execute("UPDATE counter_snapshot SET kept=7")
        self.assertEqual(self.check()["differences"], ["counter_snapshot"])

    def test_interaction_protection_and_midnight(self):
        for i in range(30):
            for j in range(3):
                self.add(i, str(j), 1, 100 + 3*i + j)
        self.db.execute("INSERT INTO action_reach_minutes VALUES(?,'2',0,1)", (START + 31,))
        self.db.execute("INSERT INTO use_minutes VALUES(?,'1',1)", (START,))
        self.add(-1, "night", 4)
        self.add(0, "night", 4)
        self.add(1439, "night", 4)
        self.add(1441, "night", 4)
        self.seal(98, 8, 84)
        result = self.check()
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["local"]["kept"], 6)
        self.assertEqual(result["today"]["kept"], 0)
        self.db.execute("UPDATE action_days SET measured=0")
        self.assertEqual(self.check()["differences"], ["action_days"])

    def test_distinct_and_continuous_evidence(self):
        for i in range(75):
            self.add(i, "site", 1, i + 1, (HOME, TOPIC, OTHER)[i % 3])
        self.seal(75, site_wave=75)
        self.assertEqual(self.check()["status"], "match")
        self.db.execute("UPDATE detail_minutes SET asn=17")
        self.assertEqual(self.check()["differences"], ["siteDistributed"])
        self.db.execute("UPDATE detail_minutes SET asn=minute,browser=CASE WHEN minute%3=0 THEN 'Safari' ELSE 'Chrome' END")
        self.assertEqual(self.check()["status"], "mismatch")
        self.db.execute("DELETE FROM detail_minutes")
        self.assertIn("detail_minutes", self.check()["differences"])

    def test_same_day_counter_can_differ_even_with_correct_snapshot(self):
        self.add(11, "bank", 6)
        self.add(20, "bank", 6)
        self.seal(12, 12)
        result = self.check()
        self.assertEqual(result["snapshot"], "match")
        self.assertEqual(result["differences"], ["toolShort"])
        self.assertEqual(result["matchedDays"], 0)

    def test_no_false_match_for_partial_days(self):
        self.assertEqual(self.check()["status"], "waiting")
        self.add(15, "foo", 3)
        self.seal(3)
        self.db.execute("UPDATE counter_days SET sealed=0")
        self.assertEqual(self.check()["status"], "waiting")
        self.db.execute("UPDATE counter_days SET sealed=1")
        self.db.execute("UPDATE history_state SET through=? WHERE name='use_minutes'", (END + 1,))
        self.assertEqual(self.check()["status"], "waiting")
        self.db.execute("UPDATE history_state SET through=?,first=? WHERE name='use_minutes'", (END + 58, START,))
        self.assertEqual(self.check()["status"], "waiting")
        self.assertEqual(self.db.execute("SELECT count(*) FROM vps_parity").fetchone()[0], 0)

    def test_daily_differences_cannot_cancel(self):
        self.add(50, "a", 2)
        self.add(55, "b", 3)
        self.seal(5)
        self.db.execute("UPDATE counts SET total=5-total")
        self.assertEqual(self.check()["differences"], ["counts"])
        self.db.execute("UPDATE counts SET total=5-total")
        self.assertEqual(self.check()["status"], "match")
        self.db.execute("INSERT INTO vps_parity VALUES('2026-12-31','match',1,'{}')")
        self.db.execute("INSERT INTO vps_parity VALUES('2026-12-29','match',2,'{}')")
        self.assertEqual(self.check()["matchedDays"], 2)

    def test_pending_baseline_and_gap(self):
        self.add(15, "a", 3)
        self.seal(3)
        self.db.execute("CREATE TABLE history_backfill(name TEXT)")
        self.db.execute("INSERT INTO history_backfill VALUES('counter_days')")
        self.assertEqual(self.check()["status"], "waiting")
        self.db.execute("DELETE FROM history_backfill")
        self.db.execute("CREATE TABLE history_gap(name,first,through)")
        self.db.execute("INSERT INTO history_gap VALUES('detail_minutes',?,?)", (START - 7, START - 2))
        self.assertEqual(self.check()["status"], "waiting")
        self.db.execute("UPDATE history_gap SET through=?", (START - 4,))
        self.assertEqual(self.check()["status"], "match")

    def test_near_uniform_and_multisite_minutes(self):
        for asn in range(1, 5):
            self.add(0, "a", 4, asn)
        self.db.execute("INSERT INTO use_minutes VALUES(?,'a',1)", (START,))
        self.add(1, "b", 16, 1)
        self.db.execute("INSERT INTO use_minutes VALUES(?,'b',1)", (START + 1,))
        self.add(2, "site", 4, 11, HOME)
        self.add(2, "site", 5, 22, TOPIC)
        self.add(10, "site", 8, 33, HOME, browser="Safari")
        self.add(10, "site", 1, 34, HOME)
        self.add(12, "site", 8, 0, HOME)
        self.seal(58, tool_short=16)
        self.assertEqual(self.check()["status"], "match")

    def test_empty_first_run(self):
        empty = sqlite3.connect(":memory:")
        self.addCleanup(empty.close)
        self.assertEqual(verify.check(empty, NOW)["status"], "waiting")


if __name__ == "__main__":
    unittest.main()
