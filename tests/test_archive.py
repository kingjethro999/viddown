import tempfile, unittest
from pathlib import Path
from viddown.archive import DownloadArchive, archive_key
class TestArchive(unittest.TestCase):
    def test_record_and_contains(self):
        with tempfile.TemporaryDirectory() as d:
            a = DownloadArchive(Path(d)/"sub"/"archive.txt")
            self.assertFalse(a.contains_url("https://x/v.mp4"))
            a.record("https://x/v.mp4", "137"); a.record("https://x/v.mp4", "137")  # idempotent
            self.assertTrue(a.contains_url("https://x/v.mp4", "137"))
            self.assertFalse(a.contains_url("https://x/v.mp4"))
            self.assertEqual(archive_key("u", "f"), "u f")
            fresh = DownloadArchive(Path(d)/"sub"/"archive.txt")
            self.assertTrue(fresh.contains_url("https://x/v.mp4", "137"))
if __name__ == "__main__": unittest.main()
