import unittest
from viddown.batch import BatchItem
from viddown.tui import TuiState, handle_key, plain_line, render_frame
class TestTuiState(unittest.TestCase):
    def type_text(self, s, text):
        for ch in text: handle_key(s, ch)
    def test_add_via_input_and_dedupe(self):
        s = TuiState(); self.type_text(s, "https://example.com/a.mp4")
        self.assertEqual(handle_key(s, "enter"), "download_selected"); self.assertEqual(len(s.queue.items), 1)
        self.type_text(s, "https://example.com/a.mp4"); s.add_from_input()
        self.assertEqual(len(s.queue.items), 1); self.assertIn("Already", s.message)
    def test_invalid_url_keeps_text(self):
        s = TuiState(); self.type_text(s, "not a url")
        self.assertFalse(s.add_from_input()); self.assertIn("Invalid URL", s.message)
        self.assertEqual(handle_key(s, "enter"), "add")  # invalid: no download triggered
    def test_list_keys_format_concurrent_output(self):
        s = TuiState(); s.queue.add("https://x/a.mp4"); s.queue.add("https://x/b.mp4")
        handle_key(s, "tab"); handle_key(s, "down"); self.assertEqual(s.selected, 1)
        self.assertEqual(handle_key(s, "f"), "format"); self.assertEqual(s.format_choice, "bestaudio")
        handle_key(s, "+"); self.assertEqual(s.concurrent, 2)
        handle_key(s, "o"); self.assertEqual(s.focus, "output")
        s.output_text = "downloads"; self.assertEqual(handle_key(s, "enter"), "output")
        self.assertEqual(s.output_dir, "downloads")
        self.assertEqual(handle_key(s, "x"), "remove"); self.assertEqual(len(s.queue.items), 1)
        self.assertEqual(handle_key(s, "enter"), "download_selected")
        self.assertEqual(handle_key(s, "q"), "quit")
class TestRender(unittest.TestCase):
    def frame_text(self, s, w=80, h=24):
        lines = render_frame(s, w, h)
        self.assertEqual(len(lines), h)
        self.assertTrue(all(len(plain_line(l)) <= w for l in lines))
        return "\n".join(plain_line(l) for l in lines)
    def test_empty_state(self):
        out = self.frame_text(TuiState())
        self.assertIn("Paste a URL and press Enter", out); self.assertIn("No downloads yet.", out)
        self.assertIn("[best] [Download]", out); self.assertIn("0 waiting", out)
    def test_cards_status_and_footer(self):
        s = TuiState()
        done = BatchItem("https://x/a.mp4", "done", title="Finished Video", bytes_done=100, bytes_total=100)
        down = BatchItem("https://x/b.mp4", "downloading", title="A Very Long Video Title That Should Wrap Onto A Second Line Nicely", bytes_done=50, bytes_total=200)
        s.queue.items = [done, down]; s.selected = 1
        out = self.frame_text(s)
        self.assertIn("COMPLETE", out); self.assertIn("DOWNLOADING 25%", out)
        self.assertIn("1 waiting · 1 done", out); self.assertIn("50%", out)
    def test_small_terminal_fits(self):
        s = TuiState(); s.queue.add("https://example.com/" + "x"*100 + ".mp4")
        out = self.frame_text(s, 40, 10)
        self.assertIn("VIDDOWN", out)
if __name__ == "__main__": unittest.main()

class TestCursesKeyNames(unittest.TestCase):
    def test_key_translation(self):
        from viddown.tui import curses_key_name
        self.assertEqual(curses_key_name(10), "enter"); self.assertEqual(curses_key_name(259), "up")
        self.assertEqual(curses_key_name(258), "down"); self.assertEqual(curses_key_name(9), "tab")
        self.assertEqual(curses_key_name(ord("q")), "q"); self.assertEqual(curses_key_name(-1), "none")

class TestRenderResponsive(unittest.TestCase):
    def _state(self):
        s = TuiState()
        s.queue.items = [
            BatchItem("https://x/a.mp4", "done", title="Finished"),
            BatchItem("https://x/b.mp4", "downloading", title="Current", bytes_done=50, bytes_total=200),
            BatchItem("https://x/c.mp4", "queued", title="Queued Video"),
            BatchItem("https://x/d.mp4", "failed", title="Failed Video", message="HTTP 403 - site refused request"),
        ]
        return s
    def test_standard_height_shows_three_cards(self):
        lines = render_frame(self._state(), 80, 24)
        out = "\n".join(plain_line(l) for l in lines)
        self.assertIn("COMPLETE", out); self.assertIn("DOWNLOADING", out); self.assertIn("QUEUED", out)
    def test_scrolled_to_failed_shows_failed_card(self):
        s = self._state(); s.selected = 3; s.focus = "list"
        out = "\n".join(plain_line(l) for l in render_frame(s, 80, 24))
        self.assertIn("FAILED", out); self.assertIn("HTTP 403", out)
    def test_narrow_footer_shows_percent_and_bracket(self):
        lines = render_frame(self._state(), 40, 14)
        footer = plain_line(lines[-2])
        self.assertIn("50%", footer); self.assertIn("]", footer); self.assertLessEqual(len(footer), 40)

class TestClearAll(unittest.TestCase):
    def test_C_clears_everything(self):
        s = TuiState(); s.focus = "list"
        for u in ("https://x/a.mp4", "https://x/b.mp4", "https://x/c.mp4"): s.queue.add(u)
        s.queue.items[0].status = "done"
        self.assertEqual(handle_key(s, "C"), "clear_all")
        self.assertEqual(len(s.queue.items), 0); self.assertIn("Cleared 3", s.message)
        self.assertEqual(handle_key(s, "C"), "clear_all")  # empty is fine too

class TestPendingDownloads(unittest.TestCase):
    def test_intents_queued_while_running_never_dropped(self):
        s = TuiState()
        for u in ("https://x/a.mp4", "https://x/b.mp4", "https://x/c.mp4"): s.queue.add(u)
        s.running = True
        self.assertEqual(s.queue_download([1, 2, 2]), [])
        self.assertEqual(s.pending_downloads, [1, 2])  # deduped, order kept
        s.running = False
        self.assertEqual(s.pop_pending(), [1, 2]); self.assertEqual(s.pending_downloads, [])
    def test_queue_download_when_idle_starts_now(self):
        s = TuiState(); s.queue.add("https://x/a.mp4")
        self.assertEqual(s.queue_download([0]), [0]); self.assertEqual(s.pending_downloads, [])
    def test_empty_enter_starts_queued_downloads(self):
        s = TuiState(); s.queue.add("https://x/a.mp4")  # focus=input, input empty
        self.assertEqual(handle_key(s, "enter"), "download_all")
        s2 = TuiState()
        self.assertEqual(handle_key(s2, "enter"), "add")  # nothing queued: just the hint message

class TestNavigationKeys(unittest.TestCase):
    def test_arrows_work_from_url_bar_focus(self):
        s = TuiState()
        for i in range(8): s.queue.add(f"https://x/{i}.mp4")
        self.assertEqual(s.focus, "input")
        handle_key(s, "down"); self.assertEqual((s.focus, s.selected), ("list", 1))
        handle_key(s, "down"); self.assertEqual(s.selected, 2)
    def test_wheel_page_home_end(self):
        s = TuiState()
        for i in range(12): s.queue.add(f"https://x/{i}.mp4")
        handle_key(s, "wheel_down"); self.assertEqual(s.selected, 1)
        handle_key(s, "page_down"); self.assertEqual(s.selected, 6)
        handle_key(s, "end"); self.assertEqual(s.selected, 11)
        handle_key(s, "page_up"); self.assertEqual(s.selected, 6)
        handle_key(s, "home"); self.assertEqual(s.selected, 0)
        handle_key(s, "wheel_up"); self.assertEqual(s.selected, 0)  # clamped
    def test_key_names_for_paging_keys(self):
        from viddown.tui import curses_key_name
        self.assertEqual(curses_key_name(338), "page_down"); self.assertEqual(curses_key_name(339), "page_up")
        self.assertEqual(curses_key_name(262), "home"); self.assertEqual(curses_key_name(360), "end")
