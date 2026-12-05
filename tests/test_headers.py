import tempfile, time, unittest
from pathlib import Path
from viddown.headers import USER_AGENTS, cookie_header, load_cookies_txt, parse_header, parse_headers
class TestHeaders(unittest.TestCase):
    def test_parse_header(self):
        self.assertEqual(parse_header("Referer: https://x/y"), ("Referer", "https://x/y"))
        self.assertEqual(parse_headers(["A: 1", "B:2"]), {"A": "1", "B": "2"})
        for bad in ["nocolon", ": v", "Bad Name: v"]:
            with self.assertRaises(Exception): parse_header(bad)
    def test_cookies_txt_matching(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"cookies.txt"
            future = str(int(time.time())+3600)
            f.write_text("# Netscape HTTP Cookie File\n"
                         f".example.com\tTRUE\t/\tFALSE\t{future}\tsession\tabc123\n"
                         f"other.com\tFALSE\t/secure\tTRUE\t{future}\ttok\tzzz\n"
                         f"exp.com\tFALSE\t/\tFALSE\t1\told\tgone\n", encoding="utf-8")
            cookies = load_cookies_txt(f)
            self.assertEqual(cookie_header(cookies, "https://sub.example.com/page"), "session=abc123")
            self.assertEqual(cookie_header(cookies, "https://other.com/secure/x"), "tok=zzz")
            self.assertEqual(cookie_header(cookies, "https://other.com/page"), "")       # path mismatch
            self.assertEqual(cookie_header(cookies, "https://exp.com/"), "")              # expired
            self.assertIn("Firefox/128", USER_AGENTS["firefox"])
if __name__ == "__main__": unittest.main()
