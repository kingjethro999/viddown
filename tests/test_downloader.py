import tempfile, unittest
from pathlib import Path
from tests.server_fixture import SEGMENTS, VIDEO_BYTES, StubServer
from viddown.client import HttpClient
from viddown.downloader import DownloadOptions, Downloader, select_candidates
from viddown.info import resolve_url_media
from viddown.models import MediaCandidate, MediaInfo
class TestDownloader(unittest.TestCase):
    def setUp(self):
        self.client = HttpClient(retries=0, retry_delay=0); self.dl = Downloader(self.client)
    def test_direct_download(self):
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/vid.mp4"), self.client)
            r = self.dl.download(info.candidates[0], info, DownloadOptions(output_dir=d))
            self.assertEqual(r.status, "downloaded"); self.assertEqual(Path(r.path).read_bytes(), VIDEO_BYTES)
    def test_resume_from_part(self):
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            cand = MediaCandidate(s.url("/vid.mp4"), title="vid", ext="mp4")
            info = MediaInfo(s.url("/vid.mp4"), "vid", [cand])
            part = Path(d)/"vid.mp4.part"; part.write_bytes(VIDEO_BYTES[:100])
            r = self.dl.download(cand, info, DownloadOptions(output_dir=d))
            self.assertEqual(Path(r.path).read_bytes(), VIDEO_BYTES)
    def test_hls_media_and_master_variant(self):
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/media.m3u8"), self.client)
            r = self.dl.download(info.candidates[0], info, DownloadOptions(output_dir=d, threads=2))
            self.assertEqual(Path(r.path).read_bytes(), SEGMENTS["seg0.ts"]+SEGMENTS["seg1.ts"])
            info = resolve_url_media(s.url("/master.m3u8"), self.client)
            best = select_candidates(info, "best")[0]
            r = self.dl.download(best, info, DownloadOptions(output_dir=d, threads=1))
            self.assertEqual(Path(r.path).read_bytes(), SEGMENTS["seg0.ts"]+SEGMENTS["seg1.ts"])
    def test_dash_download(self):
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/manifest.mpd"), self.client)
            r = self.dl.download(info.candidates[0], info, DownloadOptions(output_dir=d))
            self.assertEqual(Path(r.path).read_bytes(), b"INITDATAINITSEG1SEGMENT2")
    def test_select_and_archive_skip(self):
        from viddown.archive import DownloadArchive
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/page.html"), self.client)
            self.assertEqual(len(select_candidates(info, "all")), len([c for c in info.candidates if c.kind != "subtitle"]))
            arch = DownloadArchive(Path(d)/"a.txt")
            opts = DownloadOptions(output_dir=d, archive=arch)
            cand = next(c for c in info.candidates if c.url.startswith(s.url("/")) and c.url.endswith("/vid.mp4"))
            self.dl.download(cand, info, opts)
            again = self.dl.download(cand, info, opts)
            self.assertEqual(again.status, "skipped")
if __name__ == "__main__": unittest.main()

class TestSizeLimits(unittest.TestCase):
    def test_max_and_min_filesize(self):
        client = HttpClient(retries=0, retry_delay=0); dl = Downloader(client)
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/vid.mp4"), client)
            with self.assertRaises(Exception):
                dl.download(info.candidates[0], info, DownloadOptions(output_dir=d, max_filesize=10))
            with self.assertRaises(Exception):
                dl.download(info.candidates[0], info, DownloadOptions(output_dir=d, min_filesize=10**9))

class TestRateLimit(unittest.TestCase):
    def test_throttle_delay_math(self):
        from viddown.downloader import throttle_delay
        self.assertAlmostEqual(throttle_delay(1000, 0.0, 1000), 1.0)
        self.assertEqual(throttle_delay(1000, 2.0, 1000), 0.0)
        self.assertEqual(throttle_delay(1000, 0.0, None), 0.0)
    def test_rate_limited_download_completes(self):
        client = HttpClient(retries=0, retry_delay=0); dl = Downloader(client)
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/vid.mp4"), client)
            r = dl.download(info.candidates[0], info, DownloadOptions(output_dir=d, rate_limit=10**9))
            self.assertEqual(Path(r.path).read_bytes(), VIDEO_BYTES)

class TestByteRangeHLS(unittest.TestCase):
    def test_single_file_byte_ranges(self):
        client = HttpClient(retries=0, retry_delay=0); dl = Downloader(client)
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/byterange.m3u8"), client)
            r = dl.download(info.candidates[0], info, DownloadOptions(output_dir=d, threads=1))
            self.assertEqual(Path(r.path).read_bytes(), b"SINGLEFILE")

class TestTemplateDirectory(unittest.TestCase):
    def test_template_trailing_slash_is_dir(self):
        client = HttpClient(retries=0, retry_delay=0); dl = Downloader(client)
        with StubServer() as s, tempfile.TemporaryDirectory() as d:
            info = resolve_url_media(s.url("/vid.mp4"), client)
            r = dl.download(info.candidates[0], info, DownloadOptions(output_dir=d, output_template="sub/"))
            self.assertEqual(Path(r.path).parent.name, "sub"); self.assertTrue(Path(r.path).is_file())

class TestBestAudioPreference(unittest.TestCase):
    def test_mp3_preferred_over_higher_tbr_webm(self):
        from viddown.models import MediaInfo as _MI
        a = MediaCandidate("https://x/a.webm", kind="audio", ext="webm", tbr=999999, format_id="w")
        b = MediaCandidate("https://x/b.mp3", kind="audio", ext="mp3", tbr=128000, format_id="m")
        info = _MI("https://x/p", None, [a, b])
        self.assertEqual(select_candidates(info, "bestaudio")[0].format_id, "m")
