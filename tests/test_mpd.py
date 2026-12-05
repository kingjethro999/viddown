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

SEGMENTLIST_MPD = """<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" mediaPresentationDuration="PT6S">
<Period><AdaptationSet mimeType="video/mp4"><Representation id="v9" bandwidth="500">
<SegmentList><Initialization sourceURL="init.mp4"/><SegmentURL media="a.m4s"/><SegmentURL media="b.m4s"/></SegmentList>
</Representation></AdaptationSet></Period></MPD>"""
TIMELINE_MPD = """<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011">
<Period><AdaptationSet mimeType="video/mp4">
<SegmentTemplate timescale="1" media="chunk-$Number$.m4s" initialization="init.mp4">
<SegmentTimeline><S t="0" d="2" r="2"/></SegmentTimeline></SegmentTemplate>
<Representation id="v3" bandwidth="900"/></AdaptationSet></Period></MPD>"""
class TestMPDVariants(unittest.TestCase):
    def test_segment_list(self):
        m = parse_mpd(SEGMENTLIST_MPD, "http://127.0.0.1:9/manifest.mpd")
        r = m.representations[0]
        self.assertEqual(r.initialization_url, "http://127.0.0.1:9/init.mp4")
        self.assertEqual(r.segment_urls, ["http://127.0.0.1:9/a.m4s", "http://127.0.0.1:9/b.m4s"])
    def test_segment_timeline(self):
        m = parse_mpd(TIMELINE_MPD, "http://127.0.0.1:9/manifest.mpd")
        r = m.representations[0]
        self.assertEqual(len(r.segment_urls), 3)
        self.assertTrue(r.segment_urls[0].endswith("/chunk-1.m4s"))
