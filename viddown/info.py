"""Resolve any URL to a MediaInfo with downloadable candidates."""
from __future__ import annotations
import re
from .errors import ExtractionError
from .extract import extract_from_html
from .models import MediaCandidate, MediaInfo
from .mpd import choose_representation, ensure_supported as mpd_supported, parse_mpd
from .m3u8 import ensure_supported as hls_supported, parse_playlist
from .urlutil import classify_url, ext_from_content_type, url_extension, validate_url

_MAX_PAGE_BYTES = 5 * 1024 * 1024

def _decode(data: bytes, content_type: str) -> str:
    charset = "utf-8"
    for part in content_type.split(";"):
        part = part.strip()
        if part.lower().startswith("charset="): charset = part.split("=", 1)[1].strip().strip('"') or charset
    return data.decode(charset, errors="replace")

def _title_from_headers(headers: dict) -> str | None:
    cd = headers.get("content-disposition", "")
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd, re.I)
    if m:
        from urllib.parse import unquote
        return unquote(m.group(1))
    m = re.search(r'filename="([^"]+)"', cd, re.I)
    return m.group(1) if m else None

def _hls_candidates(text: str, url: str, title: str | None) -> list[MediaCandidate]:
    pl = parse_playlist(text, url); hls_supported(pl)
    if pl.is_master:
        out = []
        for i, v in enumerate(pl.variants, 1):
            out.append(MediaCandidate(url=v.uri, kind="video", title=title, ext="mp4", format_id=f"hls-{i}",
                protocol="m3u8_native", width=v.width, height=v.height, tbr=float(v.bandwidth) if v.bandwidth else None, source="playlist"))
        return out
    return [MediaCandidate(url=url, kind="video", title=title, ext="mp4", format_id="hls", protocol="m3u8_native", source="playlist")]

def _dash_candidates(text: str, url: str, title: str | None) -> list[MediaCandidate]:
    man = parse_mpd(text, url); mpd_supported(man)
    out = []
    for r in man.representations:
        kind = "audio" if (r.mime_type or "").startswith("audio/") else "video"
        out.append(MediaCandidate(url=url, kind=kind, title=title, ext="mp4", format_id=f"dash-{r.id}",
            protocol="http_dash_segments", width=r.width, height=r.height,
            tbr=float(r.bandwidth) if r.bandwidth else None, mime_type=r.mime_type, source="playlist"))
    return out

def resolve_url_media(url: str, client, extra_headers: dict | None = None) -> MediaInfo:
    validate_url(url)
    with client.stream(url, extra_headers) as resp:
        final_url = resp.geturl() or url
        headers = {k.lower(): v for k, v in resp.headers.items()}
        ctype = headers.get("content-type", "")
        kind = classify_url(final_url, ctype)
        title = _title_from_headers(headers)
        if kind == "media":
            cand = MediaCandidate(url=final_url, kind=("audio" if ctype.startswith("audio/") else "video"),
                title=title, ext=(url_extension(final_url).lstrip(".") or ext_from_content_type(ctype) or None),
                mime_type=ctype.split(";")[0].strip() or None, protocol="https", source="direct")
            cand.format_id = "1"
            return MediaInfo(final_url, title, [cand], {"Referer": final_url})
        data = resp.read(_MAX_PAGE_BYTES + 1)
        if len(data) > _MAX_PAGE_BYTES:
            raise ExtractionError(f"page at {final_url} is larger than 5 MiB; refusing to parse it as HTML")
        text = _decode(data, ctype)
        if kind == "hls": return MediaInfo(final_url, title, _hls_candidates(text, final_url, title), {"Referer": final_url})
        if kind == "dash": return MediaInfo(final_url, title, _dash_candidates(text, final_url, title), {"Referer": final_url})
        info = extract_from_html(text, final_url)
        if not info.candidates:
            raise ExtractionError(
                f"no downloadable media found at {final_url}. The page may use JavaScript players, "
                "require login (try --cookies with your own export), or block bots (try --user-agent/--referer).")
        return info

def format_candidates(info: MediaInfo) -> str:
    lines = [f"URL: {info.webpage_url}"]
    if info.title: lines.append(f"Title: {info.title}")
    lines.append(f"{'ID':<8} {'KIND':<10} {'EXT':<6} {'RESOLUTION':<12} {'TBR':<12} PROTOCOL  URL")
    for c in info.candidates:
        res = f"{c.width}x{c.height}" if c.width and c.height else "-"
        tbr = f"{c.tbr/1000:.0f}k" if c.tbr else "-"
        lines.append(f"{(c.format_id or '-'):<8} {c.kind:<10} {(c.ext or '-'):<6} {res:<12} {tbr:<12} {c.protocol or '-':<18} {c.url}")
    return "\n".join(lines)
