import unittest
from pathlib import Path
from viddown.config import _mini_toml
ROOT = Path(__file__).resolve().parent.parent
class TestExamples(unittest.TestCase):
    def test_config_example_parses(self):
        text = (ROOT/"examples"/"config.toml.example").read_text(encoding="utf-8")
        data = _mini_toml(text)
        self.assertIn("output_dir", data); self.assertEqual(data["retries"], 5)
    def test_batch_example_lines(self):
        lines = [l for l in (ROOT/"examples"/"batch_urls.txt").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
        self.assertGreaterEqual(len(lines), 1)
        self.assertTrue(all(l.startswith("http") for l in lines))
if __name__ == "__main__": unittest.main()
