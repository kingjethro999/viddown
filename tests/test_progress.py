import io, unittest
from viddown.progress import Progress, format_bytes, format_eta
class TestProgress(unittest.TestCase):
    def test_formatting(self):
        self.assertEqual(format_bytes(512), "512 B"); self.assertEqual(format_bytes(2048), "2.0 KiB")
        self.assertEqual(format_eta(65), "01:05"); self.assertEqual(format_eta(None), "?")
    def test_update_and_finish(self):
        buf = io.StringIO(); p = Progress(enabled=True, stream=buf, min_interval=0)
        p.update(50, 100); p.update(100, 100); p.finish("done")
        out = buf.getvalue(); self.assertIn("50.0%", out); self.assertIn("100.0%", out); self.assertIn("done", out)
    def test_disabled_is_silent(self):
        buf = io.StringIO(); Progress(enabled=False, stream=buf).update(10, 10)
        self.assertEqual(buf.getvalue(), "")
if __name__ == "__main__": unittest.main()
