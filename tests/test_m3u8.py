import unittest
from tests.server_fixture import MASTER_M3U8, MEDIA_M3U8
from viddown.m3u8 import choose_variant, ensure_supported, parse_attributes, parse_playlist
class TestM3U8(unittest.TestCase):
    def test_master(self):
        pl = parse_playlist(MASTER_M3U8.decode(), "http://127.0.0.1:9/master.m3u8")
        self.assertTrue(pl.is_master); self.assertEqual(len(pl.variants), 2)
        self.assertEqual(pl.variants[1].height, 720)
        self.assertEqual(choose_variant(pl.variants, "best").bandwidth, 2500000)
        self.assertEqual(choose_variant(pl.variants, "worst").height, 360)
        self.assertEqual(choose_variant(pl.variants, "1").height, 360)
        with self.assertRaises(Exception): choose_variant(pl.variants, "9")
    def test_media_and_attrs(self):
        pl = parse_playlist(MEDIA_M3U8.decode(), "http://127.0.0.1:9/media.m3u8")
        self.assertTrue(pl.endlist); self.assertEqual(len(pl.segments), 2)
        self.assertEqual(pl.segments[0].uri, "http://127.0.0.1:9/seg0.ts"); self.assertEqual(pl.segments[0].duration, 4.0)
        self.assertEqual(parse_attributes('A=1,B="x,y",C=2'), {"A": "1", "B": "x,y", "C": "2"})
    def test_encrypted_rejected_and_byterange(self):
        pl = parse_playlist('#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="k"\n#EXT-X-BYTERANGE:100@200\n#EXTINF:1,\nseg.ts\n#EXT-X-ENDLIST\n', "http://127.0.0.1:9/x.m3u8")
        self.assertTrue(pl.encrypted); self.assertEqual(pl.segments[0].byte_range, (200, 100))
        with self.assertRaises(Exception): ensure_supported(pl)
        with self.assertRaises(Exception): parse_playlist("not a playlist", "http://x/a.m3u8")
if __name__ == "__main__": unittest.main()
