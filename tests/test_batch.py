import tempfile, time, unittest
from pathlib import Path
from viddown.batch import BatchItem, BatchQueue, parse_batch_text, run_batch
from viddown.errors import VidDownError
from viddown.models import DownloadResult
class TestParseBatch(unittest.TestCase):
    def test_comments_blanks_and_invalid(self):
        self.assertEqual(parse_batch_text("# note\n\nhttps://x/a.mp4\n https://y/b.m3u8 \n"), ["https://x/a.mp4", "https://y/b.m3u8"])
        with self.assertRaises(Exception): parse_batch_text("file:///etc/passwd")
class TestBatchQueue(unittest.TestCase):
    def test_add_dedupe_persist_move_clear(self):
        with tempfile.TemporaryDirectory() as d:
            q = BatchQueue(); q.add("https://x/a.mp4"); item, is_new = q.add("https://x/a.mp4")
            self.assertFalse(is_new); q.add("https://x/b.mp4"); q.add("https://x/c.mp4")
            q.move(2, 0); self.assertEqual(q.items[0].url, "https://x/c.mp4")
            q.items[0].status = "done"; q.items[1].status = "failed"
            self.assertEqual(q.clear_completed(), 1); self.assertEqual(q.clear_failed(), 1)
            path = Path(d)/"q.json"; q.save(path)
            loaded = BatchQueue.load(path); self.assertEqual(loaded.urls(), q.urls())
            self.assertEqual(loaded.counts()["queued"], 1)
    def test_overall_percent(self):
        q = BatchQueue([BatchItem("https://x/a", "done"), BatchItem("https://x/b", "queued")])
        self.assertEqual(q.overall_percent(), 50)
class TestRunBatch(unittest.TestCase):
    def test_sequential_and_error_capture(self):
        items = [BatchItem("https://x/1.mp4"), BatchItem("https://x/2.mp4")]
        def proc(item):
            if item.url.endswith("2.mp4"): raise VidDownError("boom")
            return DownloadResult(item.url, Path("/tmp")/"1.mp4", "downloaded", 10)
        results = run_batch(items, proc)
        self.assertEqual([r.status for r in results], ["downloaded", "error"])
        self.assertEqual(items[0].status, "done"); self.assertEqual(items[1].status, "failed"); self.assertIn("boom", items[1].message)
    def test_concurrent_preserves_order(self):
        items = [BatchItem(f"https://x/{i}.mp4") for i in range(5)]
        seen = []
        def proc(item):
            time.sleep(0.02 * (5 - int(item.url.rsplit("/",1)[1].split(".")[0])))
            return DownloadResult(item.url, None, "downloaded", 1)
        results = run_batch(items, proc, workers=3, on_item=lambda i, r: seen.append(i.url))
        self.assertEqual([r.url for r in results], [i.url for i in items])
        self.assertEqual(len(seen), 5)
if __name__ == "__main__": unittest.main()
