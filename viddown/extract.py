"""Discover downloadable media in HTML: meta tags, video/audio/source/track
elements, media links, and bare media URLs in page text/scripts."""
from __future__ import annotations
import re
from html.parser import HTMLParser
from urllib.parse import urlparse
from .errors import ExtractionError
from .models import MediaCandidate, MediaInfo
from .urlutil import classify_url, resolve_url, url_extension, validate_url

_URL_RE = re.compile(r"https?://[^\s\"'<>\)\]]+")
_MEDIA_URL_RE = re.compile(r"https?://[^\s\"'<>\)\]]+?\.(?:mp4|webm|mkv|mov|m3u8|mpd|mp3|m4a|aac|ogg|opus|wav|flac|vtt|srt)(?:\?[^\s\"'<>\)\]]*)?", re.I)
_SKIP_PREFIXES = ("data:", "blob:", "javascript:", "about:", "mailto:")

def _kind_for(url: str, mime: str = "", tag: str = "") -> str:
    ext = url_extension(url)
    if ext in (".vtt", ".srt", ".ass"): return "subtitle"
    if ext in (".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".flac") or mime.startswith("audio/"): return "audio"
    if ext in (".jpg", ".jpeg", ".png", ".webp") or mime.startswith("image/"): return "image"
    if ext in (".m3u8", ".mpd"): return "playlist"
    if tag == "audio": return "audio"
    if tag in ("video", "source", "embed"): return "video"
    return "video"

def _ext_for(url: str, mime: str = "") -> str:
    ext = url_extension(url).lstrip(".")
    if ext: return ext
    return {"video/mp4": "mp4", "video/webm": "webm", "audio/mpeg": "mp3"}.get(mime.split(";")[0].strip(), "")

class _Extractor(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.stack: list[str] = []
        self.title_parts: list[str] = []; self.in_title = False
        self.meta: dict[str, str] = {}
        self.raw: list[MediaCandidate] = []
    def _add(self, url, kind="video", source="page", mime="", title=None, language=None):
        if not url: return
        url = str(url).strip()
        if not url or url.lower().startswith(_SKIP_PREFIXES) or url.startswith("#"): return
        try: absolute = resolve_url(self.base_url, url)
        except Exception: return
        self.raw.append(MediaCandidate(url=absolute, kind=kind, title=title, ext=_ext_for(absolute, mime) or None,
                                        mime_type=mime or None, protocol=classify_url(absolute, mime), source=source, language=language))
    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title": self.in_title = True
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key: self.meta[key] = a.get("content", "")
        elif tag == "video":
            self._add(a.get("src"), "video", "page", a.get("type", ""))
        elif tag == "audio":
            self._add(a.get("src"), "audio", "page", a.get("type", ""))
        elif tag == "source":
            media_tag = next((t for t in reversed(self.stack) if t in ("video", "audio")), "")
            kind = "audio" if media_tag == "audio" else "video"
            self._add(a.get("src"), kind, "page", a.get("type", ""))
        elif tag == "track":
            self._add(a.get("src"), "subtitle", "page", a.get("type", "text/vtt"), language=a.get("srclang") or a.get("label") or None)
        elif tag == "embed":
            self._add(a.get("src"), _kind_for(a.get("src", ""), a.get("type", ""), "embed"), "page", a.get("type", ""))
        elif tag == "a":
            href = a.get("href", "")
            if url_extension(href) in (".mp4", ".webm", ".mkv", ".mov", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".flac", ".vtt", ".srt", ".jpg", ".jpeg", ".png", ".webp"):
                self._add(href, _kind_for(href), "link")
        if tag not in ("meta", "link", "source", "track", "embed", "img", "br", "hr", "input"):
            self.stack.append(tag)
    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
        if self.stack and self.stack[-1] == tag: self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag: self.stack.pop()
            if self.stack: self.stack.pop()
    def handle_data(self, data):
        if self.in_title: self.title_parts.append(data)
