import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from viddown.config import build_config, config_dir, default_config_path, load_config
class TestConfig(unittest.TestCase):
    def test_missing_file_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = build_config(path=Path(d)/"nope.toml")
            self.assertEqual(cfg.retries, 3); self.assertIsNone(cfg.output_dir)
    def test_file_values_and_cli_override_wins(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"config.toml"
            f.write_text('output_dir = "downloads"\nretries = 7\nquiet = true\nunknown_key = 1\n', encoding="utf-8")
            cfg = build_config({"retries": 1}, path=f)
            self.assertEqual(cfg.output_dir, "downloads"); self.assertEqual(cfg.retries, 1); self.assertTrue(cfg.quiet)
    def test_home_env_path(self):
        with patch.dict(os.environ, {"VIDDOWN_HOME": "/tmp/vd-home"}):
            self.assertEqual(config_dir(), Path("/tmp/vd-home")); self.assertEqual(default_config_path().name, "config.toml")
    def test_invalid_toml_raises(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"config.toml"; f.write_text("this is = = not toml [[[", encoding="utf-8")
            with self.assertRaises(Exception): load_config(f)
if __name__ == "__main__": unittest.main()
