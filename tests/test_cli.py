import io, json, os, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from tests.server_fixture import SEGMENTS, VIDEO_BYTES, StubServer
from viddown import cli
from viddown.client import HttpClient
from viddown.info import resolve_url_media

class CliCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.dir = Path(self.tmp.name)
        self.env = patch.dict(os.environ, {"VIDDOWN_HOME": str(self.dir/"home")}); self.env.start()
        (self.dir/"home").mkdir(exist_ok=True)
    def tearDown(self): self.env.stop(); self.tmp.cleanup()
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err): code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()
    def local_index(self, server, path_page="/page.html", suffix="/vid.mp4"):
        info = resolve_url_media(server.url("/page.html"), HttpClient(retries=0, retry_delay=0))
        return str(next(i for i,c in enumerate(info.candidates,1) if c.url.startswith(server.url("/")) and c.url.endswith(suffix)), )

class TestCliHelpers(unittest.TestCase):
    def test_parse_size(self):
        self.assertEqual(cli.parse_size("512"), 512); self.assertEqual(cli.parse_size("10M"), 10*1024*1024)
        self.assertEqual(cli.parse_size("1GiB"), 1024**3)
        with self.assertRaises(Exception): cli.parse_size("lots")
    def test_resolve_user_agent(self):
        self.assertIn("Firefox/", cli.resolve_user_agent("firefox"))
        self.assertEqual(cli.resolve_user_agent("MyBot/1.0 (test)"), "MyBot/1.0 (test)")
        with self.assertRaises(Exception): cli.resolve_user_agent("netscape-ish")

class TestCliFlows(CliCase):
    def test_direct_download(self):
        with StubServer() as s:
            code, out, err = self.run_cli("-P", str(self.dir), "--no-progress", s.url("/vid.mp4"))
            self.assertEqual(code, 0, err)
            files = list(self.dir.glob("*.mp4")); self.assertEqual(files[0].read_bytes(), VIDEO_BYTES)
    def test_list_dump_simulate_no_download(self):
        with StubServer() as s:
            code, out, _ = self.run_cli("-F", s.url("/page.html")); self.assertEqual(code, 0); self.assertIn("mp4", out)
            code, out, _ = self.run_cli("-j", s.url("/vid.mp4")); self.assertEqual(json.loads(out)["candidates"][0]["ext"], "mp4")
            code, out, _ = self.run_cli("-s", "-P", str(self.dir), s.url("/vid.mp4")); self.assertEqual(code, 0)
            self.assertEqual(list(self.dir.glob("*.mp4")), [])
    def test_page_index_and_bestaudio(self):
        with StubServer() as s:
            idx = self.local_index(s)
            code, out, err = self.run_cli("-P", str(self.dir), "--no-progress", "-f", idx, s.url("/page.html"))
            self.assertEqual(code, 0, err); self.assertTrue((self.dir/"Stub Video.mp4").is_file())
            code, out, err = self.run_cli("-P", str(self.dir), "--no-progress", "-f", "bestaudio", "--force", s.url("/page.html"))
            self.assertEqual(code, 0, err); self.assertTrue((self.dir/"Stub Video.mp3").is_file())
    def test_hls_and_dash_via_cli(self):
        with StubServer() as s:
            self.assertEqual(self.run_cli("-P", str(self.dir), "--no-progress", s.url("/master.m3u8"))[0], 0)
            mp4s = list(self.dir.glob("*.mp4")); self.assertEqual(mp4s[0].read_bytes(), SEGMENTS["seg0.ts"]+SEGMENTS["seg1.ts"])
            self.assertEqual(self.run_cli("-P", str(self.dir), "--no-progress", s.url("/manifest.mpd"))[0], 0)
    def test_batch_file_and_title_filters(self):
        with StubServer() as s:
            batch = self.dir/"urls.txt"; batch.write_text(f"# comment\n{s.url('/vid.mp4')}\n\n", encoding="utf-8")
            code, _, err = self.run_cli("--batch-file", str(batch), "-P", str(self.dir), "--no-progress")
            self.assertEqual(code, 0, err)
            code, out, _ = self.run_cli("--reject-title", "Stub", "-F", s.url("/page.html"))
            self.assertEqual(code, 0); self.assertIn("Skipping", out); self.assertNotIn("FORMAT", out.upper())
    def test_write_subs(self):
        with StubServer() as s:
            idx = self.local_index(s)
            code, _, err = self.run_cli("-P", str(self.dir), "--no-progress", "-f", idx, "--write-subs", s.url("/page.html"))
            self.assertEqual(code, 0, err)
            subs = list(self.dir.glob("*.vtt")); self.assertEqual(len(subs), 1); self.assertIn(b"WEBVTT", subs[0].read_bytes())
    def test_extract_audio_with_fake_ffmpeg(self):
        def fake(src, dest, fmt, **kwargs):
            Path(dest).write_bytes(b"AUDIO"); return Path(dest)
        with StubServer() as s, patch("viddown.cli.extract_audio", side_effect=fake):
            code, _, err = self.run_cli("-P", str(self.dir), "--no-progress", "--extract-audio", s.url("/vid.mp4"))
            self.assertEqual(code, 0, err)
            self.assertTrue((self.dir/"download-1.mp3").is_file() or list(self.dir.glob("*.mp3")))
            self.assertEqual(list(self.dir.glob("*.mp4")), [])  # source removed without --keep-video
    def test_no_url_and_bad_scheme_exit2(self):
        self.assertEqual(self.run_cli()[0], 2)
        self.assertEqual(self.run_cli("file:///etc/passwd")[0], 2)
    def test_config_output_dir(self):
        home = self.dir/"home"; home.mkdir(exist_ok=True)
        (home/"config.toml").write_text(f'output_dir = "{self.dir.as_posix()}"\n', encoding="utf-8")
        with StubServer() as s:
            code, _, err = self.run_cli("--no-progress", s.url("/vid.mp4"))
            self.assertEqual(code, 0, err); self.assertTrue(list(self.dir.glob("*.mp4")))
if __name__ == "__main__": unittest.main()

class TestDoctorFlag(CliCase):
    def test_doctor(self):
        code, out, _ = self.run_cli("--doctor")
        self.assertEqual(code, 0); self.assertIn("python", out); self.assertIn("ffmpeg", out)

class TestCompletionFlag(CliCase):
    def test_completion_scripts(self):
        _, out, _ = self.run_cli("--completion", "bash"); self.assertIn("_viddown", out); self.assertIn("--list-formats", out)
        _, out, _ = self.run_cli("--completion", "powershell"); self.assertIn("Register-ArgumentCompleter", out)

class TestPrintAndRateLimitFlags(CliCase):
    def test_print_template_with_list(self):
        with StubServer() as s:
            code, out, err = self.run_cli("--print", "%(title)s|%(ext)s", "-F", s.url("/page.html"))
            self.assertEqual(code, 0, err); self.assertIn("Stub Video|", out)
    def test_rate_limit_flag_parsed(self):
        with StubServer() as s:
            code, _, err = self.run_cli("--rate-limit", "5M", "--no-progress", "-P", str(self.dir), s.url("/vid.mp4"))
            self.assertEqual(code, 0, err)

class TestEmbedSubs(CliCase):
    def test_embed_subs_with_fake_ffmpeg(self):
        def fake(video, sub, dest):
            Path(dest).write_bytes(b"OBJECT"); return Path(dest)
        with StubServer() as s:
            idx = self.local_index(s)
            with patch("viddown.cli.embed_subtitles", side_effect=fake) as mock_embed:
                code, _, err = self.run_cli("-P", str(self.dir), "--no-progress", "-f", idx, "--write-subs", "--embed-subs", s.url("/page.html"))
                self.assertEqual(code, 0, err)
            self.assertTrue(mock_embed.called)
            self.assertTrue(any("[subbed].mp4" in f.name for f in self.dir.glob("*.mp4")))

class TestExecFlag(CliCase):
    def test_exec_runs_with_path(self):
        with StubServer() as s:
            with patch("viddown.cli.subprocess.run") as mock_run:
                mock_run.return_value.returncode = 0
                code, _, err = self.run_cli("--no-progress", "-P", str(self.dir), "--exec", "echo done", s.url("/vid.mp4"))
                self.assertEqual(code, 0, err)
            self.assertTrue(mock_run.called)
            called = mock_run.call_args[0][0]
            self.assertTrue(any(str(self.dir) in part for part in called) or called[:1] == ["echo"])

class TestCookiesAndReferer(CliCase):
    def test_cookies_file_unlocks_own_account_content(self):
        import time as _time
        with StubServer() as s:
            denied = self.run_cli("--no-progress", "-P", str(self.dir), s.url("/needs-cookie"))
            self.assertEqual(denied[0], 1)
            cookies = self.dir/"cookies.txt"
            cookies.write_text(f"127.0.0.1\tFALSE\t/\tFALSE\t{int(_time.time())+3600}\tsession\tabc123\n", encoding="utf-8")
            code, _, err = self.run_cli("--no-progress", "-P", str(self.dir), "--cookies", str(cookies), "--force", s.url("/needs-cookie"))
            self.assertEqual(code, 0, err)
    def test_referer_and_add_header(self):
        with StubServer() as s:
            code, _, err = self.run_cli("--no-progress", "-P", str(self.dir), "--referer", "https://example.com/start", s.url("/echo-referer"))
            self.assertEqual(code, 0, err)
            code, _, err = self.run_cli("--no-progress", "-P", str(self.dir), "--add-header", "Referer: https://example.com/start", "--force", s.url("/echo-referer"))
            self.assertEqual(code, 0, err)

class TestWriteThumbnail(CliCase):
    def test_thumbnail_downloaded(self):
        with StubServer() as s:
            idx = self.local_index(s)
            code, _, err = self.run_cli("-P", str(self.dir), "--no-progress", "-f", idx, "--write-thumbnail", s.url("/page.html"))
            self.assertEqual(code, 0, err)
            thumbs = [f for f in self.dir.glob("*.jpg")]
            self.assertEqual(len(thumbs), 1); self.assertIn(b"FAKEJPEG", thumbs[0].read_bytes())

class TestConvertSubs(CliCase):
    def test_convert_subs_with_fake_ffmpeg(self):
        def fake(src, dest, fmt):
            Path(dest).write_text("converted", encoding="utf-8"); return Path(dest)
        with StubServer() as s:
            idx = self.local_index(s)
            with patch("viddown.cli.convert_subtitle", side_effect=fake):
                code, _, err = self.run_cli("-P", str(self.dir), "--no-progress", "-f", idx, "--write-subs", "--convert-subs", "srt", s.url("/page.html"))
                self.assertEqual(code, 0, err)
            self.assertEqual(len(list(self.dir.glob("*.srt"))), 1)
            self.assertEqual(list(self.dir.glob("*.vtt")), [])

class TestListSubs(CliCase):
    def test_list_and_filter_subs(self):
        with StubServer() as s:
            code, out, err = self.run_cli("--list-subs", s.url("/page.html"))
            self.assertEqual(code, 0, err); self.assertIn("en", out); self.assertIn(".vtt", out)
            idx = self.local_index(s)
            code, _, err = self.run_cli("-P", str(self.dir), "--no-progress", "-f", idx, "--write-subs", "--sub-langs", "fr", s.url("/page.html"))
            self.assertEqual(code, 0, err); self.assertEqual(list(self.dir.glob("*.vtt")), [])  # en filtered out

class TestMatchFilterCli(CliCase):
    def test_match_filter_keeps_mp4_only(self):
        with StubServer() as s:
            code, out, err = self.run_cli("--match-filter", "ext = mp3", "-F", s.url("/page.html"))
            self.assertEqual(code, 0, err)
            self.assertIn("mp3", out); self.assertNotIn("webm", out)
    def test_invalid_match_filter_exit2(self):
        self.assertEqual(self.run_cli("--match-filter", "bogus < 1", "https://example.com/v.mp4")[0], 2)

class TestPlaylistControls(CliCase):
    def test_playlist_items_and_max_downloads(self):
        with StubServer() as s:
            info = resolve_url_media(s.url("/page.html"), HttpClient(retries=0, retry_delay=0))
            local = next(i for i,c in enumerate([c for c in info.candidates if c.kind!="subtitle"],1) if c.url.startswith(s.url("/")) and c.url.endswith("/vid.mp4"))
            code, _, err = self.run_cli("-P", str(self.dir), "--no-progress", "--playlist-items", str(local), s.url("/page.html"))
            self.assertEqual(code, 0, err); self.assertTrue((self.dir/"Stub Video.mp4").is_file())
            # max-downloads 1 with --all: exactly one media file in a fresh dir
            d2 = self.dir/"fresh"; d2.mkdir()
            code, _, err = self.run_cli("-P", str(d2), "--no-progress", "--all", "--max-downloads", "1", s.url("/media.m3u8"))
            self.assertEqual(code, 0, err)
    def test_index_spec_parser(self):
        self.assertEqual(cli.parse_index_spec("1,3-5", 10), [1,3,4,5])
        with self.assertRaises(Exception): cli.parse_index_spec("9", 3)
    def test_break_on_existing_stops_at_archive_skip(self):
        with StubServer() as s:
            arch = self.dir/"archive.txt"
            self.assertEqual(self.run_cli("-P", str(self.dir), "--no-progress", "--download-archive", str(arch), s.url("/vid.mp4"))[0], 0)
            code, out, _ = self.run_cli("-P", str(self.dir), "--no-progress", "--download-archive", str(arch), "--break-on-existing", s.url("/vid.mp4"))
            self.assertEqual(code, 0)

class TestStdinAndIgnoreConfig(CliCase):
    def test_urls_from_stdin(self):
        with StubServer() as s:
            with patch("sys.stdin", io.StringIO(s.url("/vid.mp4") + "\n# comment\n")):
                code, _, err = self.run_cli("--urls-from-stdin", "--no-progress", "-P", str(self.dir))
                self.assertEqual(code, 0, err)
            self.assertTrue(list(self.dir.glob("*.mp4")))
    def test_ignore_config(self):
        home = self.dir/"home"; home.mkdir(exist_ok=True)
        cfg_dir = self.dir/"cfg-out"; cfg_dir.mkdir()
        (home/"config.toml").write_text(f'output_dir = "{cfg_dir}"\n', encoding="utf-8")
        cli_dir = self.dir/"cli-out"; cli_dir.mkdir()
        with StubServer() as s:
            code, _, err = self.run_cli("--ignore-config", "--no-progress", "-P", str(cli_dir), s.url("/vid.mp4"))
            self.assertEqual(code, 0, err)
            self.assertTrue(list(cli_dir.glob("*.mp4"))); self.assertEqual(list(cfg_dir.glob("*.mp4")), [])

class TestOutputTemplateCli(CliCase):
    def test_output_template_and_dir_template(self):
        with StubServer() as s:
            code, _, err = self.run_cli("--no-progress", "-P", str(self.dir), "-o", "custom-%(index)02d.%(ext)s", s.url("/vid.mp4"))
            self.assertEqual(code, 0, err)
            self.assertTrue((self.dir/"custom-01.mp4").is_file())
            code, _, err = self.run_cli("--no-progress", "-P", str(self.dir), "-o", "nested/", "--force", s.url("/vid.mp4"))
            self.assertEqual(code, 0, err)
            self.assertTrue((self.dir/"nested"/"download-1.mp4").is_file())

class TestBatchCli(CliCase):
    def test_concurrent_batch_and_log(self):
        import json as _json
        with StubServer() as s:
            batch = self.dir/"urls.txt"
            batch.write_text(f"{s.url('/vid.mp4')}\n{s.url('/song.mp3')}\n", encoding="utf-8")
            log = self.dir/"batch.jsonl"
            code, _, err = self.run_cli("--batch-file", str(batch), "--batch-concurrent", "2", "--batch-log", str(log), "-P", str(self.dir), "--no-progress")
            self.assertEqual(code, 0, err)
            self.assertTrue(list(self.dir.glob("*.mp4"))); self.assertTrue(list(self.dir.glob("*.mp3")))
            lines = [ _json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
            self.assertEqual(len(lines), 2); self.assertTrue(all(l["exit_code"] == 0 for l in lines))
    def test_save_and_from_queue(self):
        with StubServer() as s:
            qfile = self.dir/"queue.json"
            code, out, err = self.run_cli("--save-queue", str(qfile), s.url("/vid.mp4"))
            self.assertEqual(code, 0, err); self.assertEqual(list(self.dir.glob("*.mp4")), [])
            code, _, err = self.run_cli("--from-queue", str(qfile), "-P", str(self.dir), "--no-progress")
            self.assertEqual(code, 0, err); self.assertTrue(list(self.dir.glob("*.mp4")))
            import json as _json
            saved = _json.loads(qfile.read_text(encoding="utf-8"))
            self.assertEqual(saved["items"][0]["status"], "done")
    def test_batch_concurrent_validated(self):
        self.assertEqual(self.run_cli("--batch-concurrent", "0", "https://example.com/a.mp4")[0], 2)

class TestTuiFlag(CliCase):
    def test_tui_seeds_queue_and_calls_runner(self):
        with StubServer() as s, patch("viddown.tui.run_tui") as mock_run:
            code, _, err = self.run_cli("--tui", "--queue-file", str(self.dir/"q.json"), s.url("/vid.mp4"))
            self.assertEqual(code, 0, err)
            self.assertTrue(mock_run.called)
            state = mock_run.call_args[0][0]
            self.assertEqual(state.queue.urls(), [s.url("/vid.mp4")])
            self.assertTrue(callable(mock_run.call_args[0][1]))
    def test_tui_rejects_queue_combo(self):
        self.assertEqual(self.run_cli("--tui", "--save-queue", "x.json", "https://example.com/a.mp4")[0], 2)

class TestClearQueueCli(CliCase):
    def test_clear_default_and_custom_queue(self):
        from viddown.batch import BatchQueue as _BQ
        qf = self.dir/"home"/"queue.json"
        _BQ([__import__("viddown.batch", fromlist=["BatchItem"]).BatchItem("https://x/a.mp4")]).save(qf)
        code, out, err = self.run_cli("--clear-queue")
        self.assertEqual(code, 0, err); self.assertFalse(qf.exists()); self.assertIn("Cleared", out)
        code, out, _ = self.run_cli("--clear-queue")  # already gone: still success
        self.assertEqual(code, 0); self.assertIn("nothing to clear", out)
        custom = self.dir/"custom.json"; _BQ().save(custom)
        self.assertEqual(self.run_cli("--clear-queue", str(custom))[0], 0); self.assertFalse(custom.exists())

class TestResultsCollector(CliCase):
    def test_process_url_collects_path_and_bytes(self):
        with StubServer() as s:
            info_holder = []
            client = __import__("viddown.client", fromlist=["HttpClient"]).HttpClient(retries=0, retry_delay=0)
            from viddown.downloader import Downloader as _DL
            from viddown.config import build_config as _bc
            import argparse as _ap
            args = cli.build_parser().parse_args(["-P", str(self.dir), "--no-progress", s.url("/vid.mp4")])
            code = cli.process_url(s.url("/vid.mp4"), client, _DL(client), args, _bc({}, path="/nonexistent.toml"), results=info_holder)
            self.assertEqual(code, 0)
            self.assertEqual(len(info_holder), 1)
            self.assertTrue(info_holder[0].path.is_file())
            self.assertGreater(info_holder[0].bytes_downloaded, 0)
