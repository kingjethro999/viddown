import unittest
from viddown.client import HttpClient, parse_content_range
from viddown.errors import DownloadError
from tests.server_fixture import StubServer, VIDEO_BYTES
class TestClient(unittest.TestCase):
    def test_fetch_and_range(self):
        with StubServer() as s:
            c = HttpClient(retries=0, retry_delay=0)
            data, hdrs = c.fetch_bytes(s.url("/vid.mp4"))
            self.assertEqual(data, VIDEO_BYTES)
            with c.stream(s.url("/vid.mp4"), range_start=100) as r:
                self.assertEqual(r.status, 206); self.assertEqual(r.read(), VIDEO_BYTES[100:])
    def test_retries_on_503_then_success(self):
        with StubServer() as s:
            c = HttpClient(retries=3, retry_delay=0)
            data, _ = c.fetch_bytes(s.url("/flaky")); self.assertEqual(data, b"finally-ok")
    def test_403_clear_error(self):
        with StubServer() as s:
            c = HttpClient(retries=0, retry_delay=0)
            with self.assertRaises(DownloadError) as cm: c.fetch_bytes(s.url("/forbidden"))
            self.assertIn("does not bypass login walls", str(cm.exception))
    def test_content_range_parse(self):
        self.assertEqual(parse_content_range("bytes 100-199/300"), (100, 199, 300))
        self.assertEqual(parse_content_range("bytes 0-9/*"), (0, 9, None))
        with self.assertRaises(Exception): parse_content_range("junk")
    def test_build_request_rejects_file_scheme(self):
        with self.assertRaises(Exception): HttpClient().build_request("file:///etc/passwd")
if __name__ == "__main__": unittest.main()

class TestClientNetOptions(unittest.TestCase):
    def test_insecure_flag_and_retry_sleep(self):
        from unittest.mock import patch as _patch
        c = HttpClient(retries=2, retry_delay=0.25, insecure=True)
        self.assertTrue(c.insecure)
        with _patch("viddown.client.time.sleep") as mock_sleep:
            c._sleep(2)
            mock_sleep.assert_called_once_with(0.5)
