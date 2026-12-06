"""Every CLI lookup is logged, and the log gives a hit rate and the missed terms."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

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

    def test_stats_without_log_is_zero(self):
        stats = json.loads(robot_mind.run(["stats"], cache_dir=self.cache))
        self.assertEqual((stats["lookups"], stats["answered"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
