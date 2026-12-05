import unittest
from viddown.models import MediaCandidate, DownloadResult
class TestModels(unittest.TestCase):
    def test_candidate_normalises_ext_and_kind(self):
        c = MediaCandidate("https://x/v.mp4", kind="VIDEO", ext=".MP4")
        self.assertEqual(c.kind, "unknown"); self.assertEqual(c.ext, "mp4")
        self.assertEqual(c.to_dict()["url"], "https://x/v.mp4")
    def test_result_dict(self):
        r = DownloadResult("https://x/v.mp4", status="skipped")
        self.assertEqual(r.to_dict()["status"], "skipped")
if __name__ == "__main__": unittest.main()
