import tempfile, unittest
from pathlib import Path
from viddown.models import MediaCandidate
from viddown.naming import default_filename, ensure_within_dir, expand_template, sanitize_filename, unique_path
class TestNaming(unittest.TestCase):
    def test_sanitize(self):
        cleaned = sanitize_filename("../../etc/passwd")
        self.assertNotIn("/", cleaned); self.assertFalse(cleaned.startswith(".."))
        self.assertEqual(cleaned, "_.._etc_passwd")
        self.assertEqual(sanitize_filename(""), "download")
        self.assertIn("_", sanitize_filename('a<b>c:d', restrict=True))
    def test_template(self):
        out = expand_template("%(title)s-%(index)02d.%(ext)s", {"title": "My Video", "index": 3, "ext": "mp4"})
        self.assertEqual(out, "My Video-03.mp4")
        with self.assertRaises(Exception): expand_template("%(n)d", {"n": "x"})
    def test_default_and_unique(self):
        c = MediaCandidate("https://x/a.webm", ext="webm")
        self.assertEqual(default_filename("Hello World", c), "Hello World.webm")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"f.mp4"; p.write_text("x")
            self.assertEqual(unique_path(p).name, "f (1).mp4")
            self.assertEqual(unique_path(p, overwrite=True), p)
    def test_confinement(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d).resolve()  # macOS /var->/private/var, Windows 8.3 short names
            self.assertEqual(ensure_within_dir("a.mp4", base).parent, base)
            with self.assertRaises(Exception): ensure_within_dir("../escape.mp4", base)
if __name__ == "__main__": unittest.main()
