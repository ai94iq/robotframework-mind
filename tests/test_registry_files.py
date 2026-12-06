"""server.json, the README ownership line and the launch script agree with the package."""
import json
import re
import unittest
from pathlib import Path

from robot_mind_app import __version__

ROOT = Path(__file__).parent.parent


class RegistryFileTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))

    def test_versions_match_the_package(self):
        package = self.manifest["packages"][0]
        self.assertEqual(self.manifest["version"], __version__)
        self.assertEqual(package["version"], __version__)
        self.assertIn(f"[mcp]=={__version__}", package["runtimeArguments"][0]["value"])

    def test_description_fits_the_registry_limit(self):
        self.assertLessEqual(len(self.manifest["description"]), 100)

    def test_readme_proves_ownership_on_its_own_line(self):
        lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        self.assertIn(f"<!-- mcp-name: {self.manifest['name']} -->", lines)

    def test_uvx_runs_a_script_named_after_the_package(self):
        project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        name = self.manifest["packages"][0]["identifier"]
        self.assertRegex(project, rf'(?m)^{re.escape(name)} = "robot_mind_mcp:main"$')


if __name__ == "__main__":
    unittest.main()
