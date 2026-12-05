"""Download engine: direct files (resumable), HLS and DASH segment assembly."""
from __future__ import annotations
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from .client import parse_content_range
from .errors import DownloadError, ExtractionError
from .models import DownloadResult, MediaCandidate, MediaInfo
from .naming import candidate_ext, default_filename, ensure_within_dir, expand_template, unique_path
from .m3u8 import ensure_supported as hls_supported, parse_playlist
from .mpd import choose_representation, ensure_supported as dash_supported, parse_mpd

CHUNK = 64 * 1024

@dataclass
class DownloadOptions:
    output_dir: object = "."
    output_template: str | None = None
    overwrite: bool = False
    resume: bool = True
    restrict_filenames: bool = False
    threads: int = 4
    archive: object | None = None
    progress: object | None = None  # callable(downloaded:int,total:int|None)->None
    quiet: bool = False

def select_candidates(info: MediaInfo, choice: str = "best") -> list[MediaCandidate]:
    media = [c for c in info.candidates if c.kind != "subtitle"] or list(info.candidates)
    if not media: raise ExtractionError("no downloadable candidates")
    if choice == "all": return list(media)
    if choice.isdigit():
        idx = int(choice)
        if 1 <= idx <= len(media): return [media[idx-1]]
        raise ExtractionError(f"format index {idx} out of range (1..{len(media)})")
    for c in media:
        if (c.format_id or "") == choice: return [c]
    if choice in ("best", "worst"):
        videos = [c for c in media if c.kind == "video"] or media
        key = lambda c: ((c.width or 0)*(c.height or 0), c.tbr or 0)
        return [(max if choice == "best" else min)(videos, key=key)]
    raise ExtractionError(f"unknown format {choice!r} (use a format id from --list-formats, an index, best, worst, or all)")

class Downloader:
    def __init__(self, client):
        self.client = client

    def _progress(self, opts: DownloadOptions, done: int, total: int | None) -> None:
        if opts.progress and not opts.quiet:
            try: opts.progress(done, total)
            except Exception: pass

    def _output_path(self, candidate: MediaCandidate, info: MediaInfo, opts: DownloadOptions, index: int) -> Path:
        title = candidate.title or info.title or f"download-{index}"
        ext = candidate_ext(candidate)
        if opts.output_template:
            fields = {"title": title, "id": candidate.format_id or str(index), "ext": ext,
                      "index": index, "kind": candidate.kind, "url": candidate.url,
                      "width": candidate.width or "", "height": candidate.height or ""}
            rel = expand_template(opts.output_template, fields, restrict=opts.restrict_filenames)
            dest = ensure_within_dir(rel, opts.output_dir)
        else:
            dest = ensure_within_dir(default_filename(title, candidate, index, restrict=opts.restrict_filenames), opts.output_dir)
        return unique_path(dest, overwrite=opts.overwrite)

    def download(self, candidate: MediaCandidate, info: MediaInfo, opts: DownloadOptions | None = None, index: int = 1) -> DownloadResult:
        opts = opts or DownloadOptions()
        if opts.archive is not None and opts.archive.contains_url(candidate.url, candidate.format_id):
            return DownloadResult(candidate.url, None, "skipped", 0, "already in download archive", candidate.format_id)
        headers = dict(info.headers or {})
        dest = self._output_path(candidate, info, opts, index)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if candidate.protocol == "m3u8_native" or candidate.url.lower().split("?")[0].endswith(".m3u8"):
            written = self._download_hls(candidate.url, dest, headers, opts)
        elif candidate.protocol == "http_dash_segments" or candidate.url.lower().split("?")[0].endswith(".mpd"):
            written = self._download_dash(candidate, dest, headers, opts)
        else:
            written = self._download_direct(candidate.url, dest, headers, opts)
        if opts.archive is not None:
            opts.archive.record(candidate.url, candidate.format_id)
        return DownloadResult(candidate.url, dest, "downloaded", written, "", candidate.format_id)

    def _download_direct(self, url: str, dest: Path, headers: dict, opts: DownloadOptions) -> int:
        part = dest.with_name(dest.name + ".part")
        resume_from = part.stat().st_size if (opts.resume and part.is_file()) else 0
        mode = "ab" if resume_from else "wb"
        total = None; downloaded = resume_from
        with self.client.stream(url, headers, range_start=resume_from) as resp:
            status = getattr(resp, "status", 200)
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            if resume_from and status == 206 and "content-range" in hdrs:
                start, _end, tot = parse_content_range(hdrs["content-range"])
                if start != resume_from:
                    raise DownloadError(f"server resumed at byte {start}, expected {resume_from}; delete {part} and retry")
                total = tot
            elif status == 200:
                resume_from = 0; mode = "wb"; downloaded = 0
                total = int(hdrs["content-length"]) if hdrs.get("content-length", "").isdigit() else None
            with part.open(mode) as fh:
                while True:
                    chunk = resp.read(CHUNK)
                    if not chunk: break
                    fh.write(chunk); downloaded += len(chunk)
                    self._progress(opts, downloaded, total)
        final_size = part.stat().st_size
        if total is not None and final_size != total:
            raise DownloadError(f"incomplete download of {url}: got {final_size} of {total} bytes (.part kept for resume)")
        os.replace(part, dest)
        return final_size

    def _fetch_segment(self, url: str, headers: dict, byte_range: tuple[int, int] | None) -> bytes:
        if not byte_range:
            data, _ = self.client.fetch_bytes(url, headers); return data
        start, length = byte_range
        with self.client.stream(url, headers, range_start=start) as resp:
            if getattr(resp, "status", 200) == 206:
                return resp.read(length)
            data = resp.read()
            return data[start:start+length]
