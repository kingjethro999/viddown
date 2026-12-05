import unittest
from viddown.ffmpeg import build_audio_command, extract_audio
class TestFFmpeg(unittest.TestCase):
    def test_command_shape(self):
        cmd = build_audio_command("ffmpeg", "in.mp4", "out.mp3", "mp3")
        self.assertEqual(cmd[:3], ["ffmpeg", "-y", "-i"]); self.assertIn("libmp3lame", cmd); self.assertEqual(cmd[-1], "out.mp3")
        with self.assertRaises(Exception): build_audio_command("ffmpeg", "a", "b", "exe")
    def test_missing_ffmpeg_is_clear_unsupported(self):
        with self.assertRaises(Exception) as cm: extract_audio("a.mp4", "b.mp3", ffmpeg="/nonexistent/ffmpeg-xyz")
        self.assertIn("ffmpeg", str(cm.exception).lower())
if __name__ == "__main__": unittest.main()

class TestEmbedSubtitles(unittest.TestCase):
    def test_missing_ffmpeg_message(self):
        with self.assertRaises(Exception) as cm:
            from viddown.ffmpeg import embed_subtitles
            embed_subtitles("v.mp4", "s.vtt", "o.mp4", ffmpeg="/nonexistent/ffmpeg-xyz")
        self.assertIn("ffmpeg", str(cm.exception).lower())

class TestAudioQuality(unittest.TestCase):
    def test_quality_replaces_qa_and_validates(self):
        cmd = build_audio_command("ffmpeg", "i.mp4", "o.mp3", "mp3", quality=0)
        self.assertEqual(cmd[cmd.index("-q:a")+1], "0")
        with self.assertRaises(Exception): build_audio_command("ffmpeg", "i", "o", "mp3", quality=99)
