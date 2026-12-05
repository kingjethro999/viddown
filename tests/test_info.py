import unittest
from tests.server_fixture import StubServer
from viddown.client import HttpClient
from viddown.info import format_candidates, resolve_url_media
class TestInfo(unittest.TestCase):
    def setUp(self): self.client = HttpClient(retries=0, retry_delay=0)
    def test_direct_media(self):
        with StubServer() as s:
            info = resolve_url_media(s.url("/vid.mp4"), self.client)
            self.assertEqual(len(info.candidates), 1); self.assertEqual(info.candidates[0].ext, "mp4")
    def test_page(self):
        with StubServer() as s:
            info = resolve_url_media(s.url("/page.html"), self.client)
            self.assertTrue(any(c.url.endswith("/vid.mp4") for c in info.candidates))
            self.assertIn("mp4", format_candidates(info))
    def test_hls_master_and_dash_expand(self):
        with StubServer() as s:
            info = resolve_url_media(s.url("/master.m3u8"), self.client)
            self.assertEqual(len(info.candidates), 2); self.assertEqual(info.candidates[0].format_id, "hls-1")
            info = resolve_url_media(s.url("/manifest.mpd"), self.client)
            self.assertEqual(info.candidates[0].protocol, "http_dash_segments")
    def test_notfound_page_raises_extraction(self):
        with StubServer() as s:
            with self.assertRaises(Exception): resolve_url_media(s.url("/missing"), self.client)
if __name__ == "__main__": unittest.main()


class TestInfoRedirectAttachment(unittest.TestCase):
    def test_redirect_and_content_disposition(self):
        client = HttpClient(retries=0, retry_delay=0)
        with StubServer() as s:
            info = resolve_url_media(s.url("/redirect"), client)
            self.assertTrue(info.candidates[0].url.endswith("/vid.mp4"))
            info = resolve_url_media(s.url("/attachment"), client)
            self.assertEqual(info.candidates[0].title, "report file.mp4")
