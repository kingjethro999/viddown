"""URL validation, normalisation and classification (http/https only)."""
from __future__ import annotations
from urllib.parse import urljoin, urlparse
from .errors import ValidationError

MEDIA_EXTS = {".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v", ".ts", ".mp3", ".m4a", ".aac",
              ".ogg", ".opus", ".wav", ".flac", ".vtt", ".srt", ".ass", ".jpg", ".jpeg", ".png", ".webp"}
HLS_EXTS = {".m3u8"}
DASH_EXTS = {".mpd"}

def validate_url(url: str) -> str:
    if not isinstance(url, str) or not url.strip():
        raise ValidationError("URL must be a non-empty string")
    u = url.strip()
    if any(ord(c) < 32 for c in u):
        raise ValidationError(f"URL contains control characters: {url!r}")
    p = urlparse(u)
    if p.scheme not in ("http", "https"):
        raise ValidationError(f"only http/https URLs are supported, got scheme {p.scheme!r} in {u!r}")
    if not p.netloc or not p.hostname:
        raise ValidationError(f"URL has no host: {u!r}")
    return u

def resolve_url(base: str, ref: str) -> str:
    return validate_url(urljoin(base, ref.strip()))

def url_extension(url: str) -> str:
    path = urlparse(str(url)).path.lower()
    _, dot, ext = path.rpartition(".")
    return "."+ext if dot and "/" not in ext and len(ext) <= 5 else ""

def classify_url(url: str, content_type: str = "") -> str:
    """Return 'hls' | 'dash' | 'media' | 'page'."""
    ext = url_extension(url)
    if ext in HLS_EXTS or "mpegurl" in content_type: return "hls"
    if ext in DASH_EXTS or "dash+xml" in content_type: return "dash"
    if ext in MEDIA_EXTS or content_type.split(";")[0].strip().startswith(("video/", "audio/", "image/")):
        return "media"
    return "page"

def ext_from_content_type(content_type: str) -> str:
    ct = content_type.split(";")[0].strip().lower()
    mapping = {"video/mp4": "mp4", "video/webm": "webm", "video/x-matroska": "mkv", "video/quicktime": "mov",
               "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/aac": "aac", "audio/ogg": "ogg",
               "audio/opus": "opus", "audio/wav": "wav", "audio/x-wav": "wav", "image/jpeg": "jpg",
               "image/png": "png", "image/webp": "webp", "text/vtt": "vtt"}
    return mapping.get(ct, "")
