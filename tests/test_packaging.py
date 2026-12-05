import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
class TestPackaging(unittest.TestCase):
    def test_versions_agree(self):
        version = (ROOT/"VERSION").read_text(encoding="utf-8").strip()
        self.assertIn(f'__version__ = "{version}"', (ROOT/"viddown"/"__init__.py").read_text(encoding="utf-8"))
        self.assertIn(f'version = "{version}"', (ROOT/"pyproject.toml").read_text(encoding="utf-8"))
    def test_readme_license_and_scope(self):
        readme = (ROOT/"README.md").read_text(encoding="utf-8")
        self.assertIn("does", readme)  # scope honesty section present
        self.assertIn("MIT", (ROOT/"LICENSE").read_text(encoding="utf-8"))
        self.assertIn("paywalls", readme)
if __name__ == "__main__": unittest.main()

class TestManifest(unittest.TestCase):
    def test_manifest_includes_docs_examples(self):
        text = (ROOT/"MANIFEST.in").read_text(encoding="utf-8")
        for needle in ("docs", "examples", "LICENSE"):
            self.assertIn(needle, text)
