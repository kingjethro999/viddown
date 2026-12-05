import unittest
from tests.server_fixture import MPD
from viddown.mpd import choose_representation, ensure_supported, parse_duration, parse_mpd
class TestMPD(unittest.TestCase):
    def test_template_manifest(self):
        m = parse_mpd(MPD.decode(), "http://127.0.0.1:9/manifest.mpd")
        self.assertEqual(m.duration, 8.0); self.assertEqual(len(m.representations), 1)
        r = m.representations[0]
        self.assertEqual(r.height, 360); self.assertEqual(r.segment_urls, ["http://127.0.0.1:9/seg-1.m4s", "http://127.0.0.1:9/seg-2.m4s"])
        self.assertEqual(r.initialization_url, "http://127.0.0.1:9/init-800000.mp4")
        self.assertEqual(choose_representation(m.representations, "best").id, "v1")
    def test_duration_and_encrypted(self):
        self.assertEqual(parse_duration("PT1H2M3.5S"), 3723.5)
        enc = MPD.decode().replace("</AdaptationSet>", "<ContentProtection schemeIdUri='x'/></AdaptationSet>")
        m = parse_mpd(enc, "http://127.0.0.1:9/manifest.mpd")
        with self.assertRaises(Exception): ensure_supported(m)
        with self.assertRaises(Exception): parse_mpd("<notmpd/>", "http://x/m.mpd")
if __name__ == "__main__": unittest.main()
