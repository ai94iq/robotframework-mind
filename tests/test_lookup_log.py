"""Every CLI lookup is logged, and the log gives a hit rate and the missed terms."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import robot_mind

FIXTURE = Path(__file__).parent / "fixture"


class LookupLogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cache = self.tmp / "cache"
        self.root = self.tmp / "repo"
        shutil.copytree(FIXTURE, self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lookup(self, command: str, term: str) -> str:
        return robot_mind.run(["--root", str(self.root), command, term], cache_dir=self.cache)

    def test_each_lookup_appends_one_line(self):
        self.lookup("ticket", "PROJ-2120")
        self.lookup("kw", "no such keyword anywhere")
        lines = (self.cache / "lookups.jsonl").read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines]
        self.assertEqual([(r["command"], r["hits"] > 0) for r in rows], [("ticket", True), ("kw", False)])

    def test_stats_reports_rate_and_misses(self):
        self.lookup("ticket", "PROJ-2120")
        self.lookup("kw", "no such keyword anywhere")
        stats = json.loads(robot_mind.run(["stats"], cache_dir=self.cache))
        self.assertEqual((stats["lookups"], stats["answered"], stats["missed"]),
                         (2, 1, [{"command": "kw", "term": "no such keyword anywhere"}]))

    def test_stats_skips_corrupt_and_blank_lines(self):
        self.lookup("ticket", "PROJ-2120")
        log = self.cache / "lookups.jsonl"
        junk = chr(10).join(["", '{"at": "2026-12-0', '{"command": "kw"}', ""])
        log.write_text(log.read_text(encoding="utf-8") + junk, encoding="utf-8")
        stats = json.loads(robot_mind.run(["stats"], cache_dir=self.cache))
        self.assertEqual((stats["lookups"], stats["answered"]), (1, 1))

    def test_stats_lists_a_missed_term_once(self):
        self.lookup("kw", "nothing here")
        self.lookup("kw", "nothing here")
        stats = json.loads(robot_mind.run(["stats"], cache_dir=self.cache))
        self.assertEqual((stats["lookups"], len(stats["missed"]), stats["rate"]), (2, 1, 0.0))

    def test_unwritable_log_still_answers(self):
        (self.cache / "lookups.jsonl").mkdir(parents=True)
        out = self.lookup("ticket", "PROJ-2120")
        self.assertNotEqual(out, "no match")

    def test_long_term_is_cut_in_the_log(self):
        self.lookup("find", "q" * 5000)
        row = json.loads((self.cache / "lookups.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(len(row["term"]), robot_mind.LOG_TERM_WIDTH)

    def test_opt_out_writes_no_log(self):
        with mock.patch.dict(os.environ, {"ROBOT_MIND_NO_LOG": "1"}):
            self.lookup("ticket", "PROJ-2120")
        self.assertFalse((self.cache / "lookups.jsonl").exists())

    def test_stats_term_still_works_as_a_search(self):
        self.assertEqual(self.lookup("kw", "stats"), "no match")

    def test_stats_without_log_is_zero(self):
        stats = json.loads(robot_mind.run(["stats"], cache_dir=self.cache))
        self.assertEqual((stats["lookups"], stats["answered"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
