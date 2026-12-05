import unittest
from tests.server_fixture import PAGE_HTML
from viddown.extract import extract_from_html, extract_from_text
class TestExtract(unittest.TestCase):
    def test_stub_page(self):
        info = extract_from_html(PAGE_HTML.decode(), "http://127.0.0.1:9/watch")
        urls = [c.url for c in info.candidates]
        self.assertEqual(info.title, "Stub Video")  # og:title beats <title>
        self.assertTrue(any(u.endswith("/vid.mp4") for u in urls))
        self.assertTrue(any(u.endswith("/song.mp3") for u in urls))
        self.assertTrue(any(u.endswith("/other.webm") for u in urls))
        self.assertTrue(any(u == "https://example.com/vid.mp4" for u in urls))  # og:video first
        self.assertTrue(any(u.endswith("/hidden.m3u8") for u in urls))          # script regex
        subs = [c for c in info.candidates if c.kind == "subtitle"]
        self.assertEqual(len(subs), 1); self.assertEqual(subs[0].language, "en")
        self.assertEqual([c.format_id for c in info.candidates], [str(i) for i in range(1, len(info.candidates)+1)])
        self.assertNotIn("/doc.pdf", " ".join(urls))
    def test_audio_source_and_dedupe(self):
        html = '<audio><source src="a.mp3"></audio><video src="a.mp3"></video>'
        info = extract_from_html(html, "https://example.com/p")
        kinds = {(c.url, c.kind) for c in info.candidates}
        self.assertIn(("https://example.com/a.mp3", "audio"), kinds)
    def test_text_and_empty(self):
        info = extract_from_text("get https://cdn.test/x.mp4 now", "https://example.com/")
        self.assertEqual(len(info.candidates), 1)
        empty = extract_from_html("<p>nothing here</p>", "https://example.com/")
        self.assertEqual(empty.candidates, [])
if __name__ == "__main__": unittest.main()
