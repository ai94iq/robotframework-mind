"""A missing robotframework fails the run instead of filling the index with error entries."""
import unittest
from pathlib import Path
from unittest import mock

import robot_mind


class MissingDependencyTests(unittest.TestCase):
    def test_import_error_is_raised(self):
        with mock.patch.object(robot_mind, "parse_robot", side_effect=ModuleNotFoundError("robot")):
            with self.assertRaises(ModuleNotFoundError):
                robot_mind.parse_file(Path("a.robot"), "a.robot")

    def test_broken_file_still_yields_error_entry(self):
        with mock.patch.object(robot_mind, "parse_robot", side_effect=ValueError("bad")):
            entries = robot_mind.parse_file(Path("a.robot"), "a.robot")
        self.assertEqual([e.kind for e in entries], ["error"])


if __name__ == "__main__":
    unittest.main()
