"""HLS playlist parsing: master variants, media segments, byte ranges, keys."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from .errors import ExtractionError, UnsupportedError
from .urlutil import resolve_url

_ATTR_RE = re.compile(r'(\w[\w-]*)=("[^"]*"|[^,]+)')

def parse_attributes(text: str) -> dict:
    out = {}
    for m in _ATTR_RE.finditer(text or ""):
        v = m.group(2)
        out[m.group(1).upper()] = v[1:-1] if len(v) >= 2 and v[0] == '"' else v
    return out

def _int(attrs, key, default=None):
    try: return int(attrs[key])
    except Exception: return default

@dataclass
class Variant:
    uri: str
    bandwidth: int | None = None
    average_bandwidth: int | None = None
    width: int | None = None
    height: int | None = None
    codecs: str | None = None
    frame_rate: float | None = None
    audio_group: str | None = None
    subtitle_group: str | None = None

@dataclass
class Rendition:
    group_id: str; name: str; type: str; uri: str | None = None; language: str | None = None; is_default: bool = False

@dataclass
class Segment:
    uri: str | None
    duration: float = 0.0
    title: str = ""
    byte_range: tuple[int, int] | None = None  # (start, length)

@dataclass
class MediaPlaylist:
    segments: list = field(default_factory=list)
    target_duration: float | None = None
    version: int | None = None
    endlist: bool = False
    encrypted: bool = False
    encryption_method: str | None = None
    is_master: bool = False
    variants: list = field(default_factory=list)
    renditions: list = field(default_factory=list)
    init_segment: str | None = None  # EXT-X-MAP URI (fMP4)

def parse_playlist(text: str, base_url: str) -> MediaPlaylist:
    lines = [l.strip() for l in (text or "").splitlines()]
    if not any(l.startswith("#EXTM3U") for l in lines):
        raise ExtractionError("not an HLS playlist (missing #EXTM3U)")
    pl = MediaPlaylist()
    pending_variant = None; pending_duration = 0.0; pending_title = ""; pending_range = None
    i = 0
    while i < len(lines):
        line = lines[i]; i += 1
        if not line: continue
        if line.startswith("#EXT-X-VERSION:"):
            try: pl.version = int(line.split(":", 1)[1])
            except ValueError: pass
        elif line.startswith("#EXT-X-TARGETDURATION:"):
            try: pl.target_duration = float(line.split(":", 1)[1])
            except ValueError: pass
        elif line.startswith("#EXT-X-STREAM-INF:"):
            pl.is_master = True; pending_variant = parse_attributes(line.split(":", 1)[1])
        elif line.startswith("#EXT-X-MEDIA:"):
            a = parse_attributes(line.split(":", 1)[1])
            uri = resolve_url(base_url, a["URI"]) if a.get("URI") else None
            pl.renditions.append(Rendition(a.get("GROUP-ID", ""), a.get("NAME", ""), a.get("TYPE", ""), uri, a.get("LANGUAGE"), a.get("DEFAULT", "").upper() == "YES"))
        elif line.startswith("#EXT-X-KEY:"):
            a = parse_attributes(line.split(":", 1)[1]); method = a.get("METHOD", "")
            if method and method.upper() != "NONE":
                pl.encrypted = True; pl.encryption_method = method
        elif line.startswith("#EXT-X-MAP:"):
            a = parse_attributes(line.split(":", 1)[1])
            if a.get("URI"): pl.init_segment = resolve_url(base_url, a["URI"])
        elif line.startswith("#EXTINF:"):
            rest = line.split(":", 1)[1]
            dur_s, _, title = rest.partition(",")
            try: pending_duration = float(dur_s)
            except ValueError: pending_duration = 0.0
            pending_title = title
        elif line.startswith("#EXT-X-BYTERANGE:"):
            rest = line.split(":", 1)[1]; length_s, _, offset_s = rest.partition("@")
            try: pending_range = (int(offset_s) if offset_s else 0, int(length_s))
            except ValueError: pending_range = None
        elif line.startswith("#EXT-X-ENDLIST"):
            pl.endlist = True
        elif line.startswith("#"):
            continue
        else:
            uri = resolve_url(base_url, line)
            if pending_variant is not None:
                res = pending_variant.get("RESOLUTION", ""); w_s, _, h_s = res.partition("x")
                pl.variants.append(Variant(uri=uri, bandwidth=_int(pending_variant, "BANDWIDTH"),
                    average_bandwidth=_int(pending_variant, "AVERAGE-BANDWIDTH"),
                    width=int(w_s) if w_s.isdigit() else None, height=int(h_s) if h_s.isdigit() else None,
                    codecs=pending_variant.get("CODECS"), audio_group=pending_variant.get("AUDIO"),
                    subtitle_group=pending_variant.get("SUBTITLES"),
                    frame_rate=float(pending_variant["FRAME-RATE"]) if pending_variant.get("FRAME-RATE", "").replace(".", "", 1).isdigit() else None))
                pending_variant = None
            else:
                pl.segments.append(Segment(uri, pending_duration, pending_title, pending_range))
            pending_duration = 0.0; pending_title = ""; pending_range = None
    return pl

def choose_variant(variants: list, choice: str = "best") -> Variant:
    if not variants: raise ExtractionError("HLS master playlist has no variants")
    if choice in ("best", "worst"):
        key = lambda v: (v.bandwidth or 0, (v.width or 0) * (v.height or 0))
        return (max if choice == "best" else min)(variants, key=key)
    if choice.isdigit():
        idx = int(choice)
        if 1 <= idx <= len(variants): return variants[idx-1]
    best = None
    for v in variants:
        if v.height == int(choice) if choice.isdigit() else False: best = v
    if best: return best
    raise ExtractionError(f"no HLS variant matching choice {choice!r} (available: 1..{len(variants)}, best, worst)")

def ensure_supported(pl: MediaPlaylist) -> None:
    if pl.encrypted:
        raise UnsupportedError(f"encrypted HLS (EXT-X-KEY METHOD={pl.encryption_method}) is not supported — VidDown does not decrypt streams")
