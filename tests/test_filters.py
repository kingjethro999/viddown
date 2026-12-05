import unittest
from viddown.filters import filter_candidates, parse_filter
from viddown.models import MediaCandidate
class TestFilters(unittest.TestCase):
    def setUp(self):
        self.a = MediaCandidate("https://x/a.mp4", kind="video", ext="mp4", height=720, duration=30, format_id="1")
        self.b = MediaCandidate("https://x/b.mp3", kind="audio", ext="mp3", duration=90, format_id="2")
    def test_parse_and_match(self):
        self.assertEqual(len(parse_filter("duration < 60 & ext = mp4")), 2)
        self.assertEqual(filter_candidates([self.a, self.b], "duration < 60"), [self.a])
        self.assertEqual(filter_candidates([self.a, self.b], "kind = audio"), [self.b])
        self.assertEqual(filter_candidates([self.a, self.b], "height >= 720"), [self.a])
    def test_none_and_invalid(self):
        self.assertEqual(filter_candidates([self.a], "tbr != 5"), [self.a])  # None != value
        self.assertEqual(filter_candidates([self.a], "tbr < 5"), [])
        for bad in ["nope", "bogus < 1", ""]:
            with self.assertRaises(Exception): parse_filter(bad)
if __name__ == "__main__": unittest.main()
