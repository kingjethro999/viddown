import unittest
from viddown.urlutil import classify_url, ext_from_content_type, resolve_url, validate_url, url_extension
class TestUrlUtil(unittest.TestCase):
    def test_validate_rejects_non_http_and_hostless(self):
        for bad in ["", "file:///etc/passwd", "ftp://x/y", "https://", "magnet:?xt=..."]:
            with self.assertRaises(Exception): validate_url(bad)
        self.assertEqual(validate_url(" https://example.com/a.mp4 "), "https://example.com/a.mp4")
    def test_classify(self):
        self.assertEqual(classify_url("https://x/a.m3u8"), "hls")
        self.assertEqual(classify_url("https://x/manifest.mpd?token=1"), "dash")
        self.assertEqual(classify_url("https://x/v.mp4"), "media")
        self.assertEqual(classify_url("https://x/watch", "video/mp4"), "media")
        self.assertEqual(classify_url("https://x/watch", "text/html"), "page")
    def test_resolve_and_ext(self):
        self.assertEqual(resolve_url("https://a/b/page.html", "../v.mp4"), "https://a/v.mp4")
        self.assertEqual(url_extension("https://a/v.WEBM?x=1"), ".webm")
        self.assertEqual(ext_from_content_type("video/mp4; charset=binary"), "mp4")
if __name__ == "__main__": unittest.main()
