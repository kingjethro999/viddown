"""Localhost stub server shared by integration tests (no real internet)."""
from __future__ import annotations
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VIDEO_BYTES = b"FAKEVIDEODATA" * 100
PAGE_HTML = b"""<!doctype html><html><head><title>Stub Page</title>
<meta property="og:title" content="Stub Video">
<meta property="og:video" content="https://example.com/vid.mp4">
<meta property="og:image" content="poster.jpg">
</head><body>
<video poster="poster.jpg"><source src="vid.mp4" type="video/mp4"></video>
<audio src="song.mp3"></audio>
<track kind="subtitles" srclang="en" label="English" src="subs/en.vtt">
<a href="other.webm">other</a> <a href="/doc.pdf">doc</a>
<script>var u="https://cdn.example.net/hidden.m3u8";</script>
</body></html>"""
SEGMENTS = {"seg0.ts": b"TSSEGMENT0" * 20, "seg1.ts": b"TSSEGMENT1" * 20}
MEDIA_M3U8 = b"#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXTINF:4.0,\nseg0.ts\n#EXTINF:4.0,\nseg1.ts\n#EXT-X-ENDLIST\n"
MASTER_M3U8 = b"""#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=640x360
low/media.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2500000,RESOLUTION=1280x720
high/media.m3u8
"""
MPD = b"""<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" mediaPresentationDuration="PT8S">
<Period><AdaptationSet mimeType="video/mp4">
<SegmentTemplate timescale="1" duration="4" media="seg-$Number$.m4s" initialization="init-$BandWidth$.mp4"/>
<Representation id="v1" bandwidth="800000" codecs="avc1" width="640" height="360"/>
</AdaptationSet></Period></MPD>"""

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="application/octet-stream", extra=None):
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)
    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/page.html", "/watch"):
            return self._send(200, PAGE_HTML, "text/html; charset=utf-8")
        if path == "/vid.mp4":
            rng = self.headers.get("Range", "")
            if rng.startswith("bytes="):
                start = int(rng[6:].split("-")[0]); chunk = VIDEO_BYTES[start:]
                return self._send(206, chunk, "video/mp4", {"Content-Range": f"bytes {start}-{len(VIDEO_BYTES)-1}/{len(VIDEO_BYTES)}"})
            return self._send(200, VIDEO_BYTES, "video/mp4")
        if path == "/song.mp3": return self._send(200, b"FAKEMP3"*50, "audio/mpeg")
        if path == "/subs/en.vtt": return self._send(200, b"WEBVTT\n\n00:00.000 --> 00:01.000\nHello\n", "text/vtt")
        if path == "/master.m3u8": return self._send(200, MASTER_M3U8, "application/vnd.apple.mpegurl")
        if path in ("/low/media.m3u8", "/high/media.m3u8", "/media.m3u8"):
            return self._send(200, MEDIA_M3U8, "application/vnd.apple.mpegurl")
        if path.endswith("/seg0.ts"): return self._send(200, SEGMENTS["seg0.ts"], "video/mp2t")
        if path.endswith("/seg1.ts"): return self._send(200, SEGMENTS["seg1.ts"], "video/mp2t")
        if path == "/manifest.mpd": return self._send(200, MPD, "application/dash+xml")
        if path == "/seg-1.m4s": return self._send(200, b"INITSEG1", "video/iso.segment")
        if path == "/seg-2.m4s": return self._send(200, b"SEGMENT2", "video/iso.segment")
        if path.startswith("/init-"): return self._send(200, b"INITDATA", "video/mp4")
        if path == "/redirect": 
            self.send_response(302); self.send_header("Location", "/vid.mp4"); self.end_headers(); return
        if path == "/forbidden": return self._send(403, b"no", "text/plain")
        if path == "/needs-cookie":
            if "session=abc123" in self.headers.get("Cookie", ""):
                return self._send(200, b"COOKIEVID"*20, "video/mp4")
            return self._send(403, b"login required", "text/plain")
        if path == "/echo-referer":
            if self.headers.get("Referer") == "https://example.com/start":
                return self._send(200, b"REFEREROK"*20, "video/mp4")
            return self._send(403, b"bad referer", "text/plain")
        if path == "/attachment":
            return self._send(200, b"ATTACHBYTES"*20, "video/mp4", {"Content-Disposition": 'attachment; filename="report file.mp4"'})
        if path == "/single.ts":
            return self._send(200, b"SINGLEFILEDATA" * 10, "video/mp2t")
        if path == "/byterange.m3u8":
            body = b"#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-BYTERANGE:6@0\n#EXTINF:4.0,\nsingle.ts\n#EXT-X-BYTERANGE:4@6\n#EXTINF:4.0,\nsingle.ts\n#EXT-X-ENDLIST\n"
            return self._send(200, body, "application/vnd.apple.mpegurl")
        if path == "/poster.jpg":
            return self._send(200, b"FAKEJPEG"*20, "image/jpeg")
        if path == "/flaky":
            self.server.flaky_count = getattr(self.server, "flaky_count", 0) + 1
            if self.server.flaky_count < 3: return self._send(503, b"busy", "text/plain")
            return self._send(200, b"finally-ok", "text/plain")
        return self._send(404, b"not found", "text/plain")

class StubServer:
    def __enter__(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start(); return self
    def __exit__(self, *exc):
        self.server.shutdown(); self.server.server_close()
    def url(self, path): return f"http://127.0.0.1:{self.port}{path}"
