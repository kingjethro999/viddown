"""Download engine: direct files (resumable), HLS and DASH segment assembly."""
from __future__ import annotations
import os, time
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
    max_filesize: int | None = None
    min_filesize: int | None = None
    rate_limit: int | None = None  # bytes/sec for direct downloads
    chunk_size: int = CHUNK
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
    if choice in ("bestaudio", "worstaudio"):
        audios = [c for c in media if c.kind == "audio"]
        if not audios: raise ExtractionError("no audio candidates available for bestaudio/worstaudio")
        pref = {"mp3": 0, "m4a": 1, "aac": 2, "opus": 3, "ogg": 4, "flac": 5, "wav": 6, "webm": 7}
        def score(c):
            return (-pref.get((c.ext or "").lower(), 9), c.tbr or 0) if choice == "bestaudio" else (pref.get((c.ext or "").lower(), 9), c.tbr or 0)
        return [(max if choice == "bestaudio" else min)(audios, key=score)]
    if choice in ("best", "worst"):
        videos = [c for c in media if c.kind == "video"] or media
        key = lambda c: ((c.width or 0)*(c.height or 0), c.tbr or 0)
        return [(max if choice == "best" else min)(videos, key=key)]
    raise ExtractionError(f"unknown format {choice!r} (use a format id from --list-formats, an index, best, worst, or all)")

def throttle_delay(session_bytes: int, elapsed: float, rate_limit: int | None) -> float:
    if not rate_limit or rate_limit <= 0: return 0.0
    return max(0.0, session_bytes / rate_limit - elapsed)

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
            template = opts.output_template
            if template.endswith(("/", "\\")):
                template = template + "%(title)s.%(ext)s"
            fields = {"title": title, "id": candidate.format_id or str(index), "ext": ext,
                      "index": index, "kind": candidate.kind, "url": candidate.url,
                      "width": candidate.width or "", "height": candidate.height or ""}
            rel = expand_template(template, fields, restrict=opts.restrict_filenames)
            dest = ensure_within_dir(rel, opts.output_dir)
        else:
            dest = ensure_within_dir(default_filename(title, candidate, index, restrict=opts.restrict_filenames), opts.output_dir)
        return unique_path(dest, overwrite=opts.overwrite)

    def download(self, candidate: MediaCandidate, info: MediaInfo, opts: DownloadOptions | None = None, index: int = 1) -> DownloadResult:
        opts = opts or DownloadOptions()
        if opts.archive is not None and opts.archive.contains_url(candidate.url, candidate.format_id):
            return DownloadResult(candidate.url, None, "skipped", 0, "already in download archive", candidate.format_id)
        # Suggested headers (e.g. Referer=page URL) must not override headers
        # the user explicitly set on the client (--referer/--add-header).
        client_keys = {k.lower() for k in getattr(self.client, "headers", {})}
        headers = {k: v for k, v in (info.headers or {}).items() if k.lower() not in client_keys}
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
            if total is not None and opts.max_filesize is not None and total > opts.max_filesize:
                raise DownloadError(f"file too large: {total} bytes exceeds --max-filesize {opts.max_filesize}")
            if total is not None and opts.min_filesize is not None and total < opts.min_filesize:
                raise DownloadError(f"file too small: {total} bytes is below --min-filesize {opts.min_filesize}")
            session_start = time.monotonic(); session_bytes = 0
            with part.open(mode) as fh:
                while True:
                    chunk = resp.read(opts.chunk_size or CHUNK)
                    if not chunk: break
                    fh.write(chunk); downloaded += len(chunk); session_bytes += len(chunk)
                    self._progress(opts, downloaded, total)
                    delay = throttle_delay(session_bytes, time.monotonic() - session_start, opts.rate_limit)
                    if delay > 0: time.sleep(delay)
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

    def _download_hls(self, url: str, dest: Path, headers: dict, opts: DownloadOptions) -> int:
        text, _ = self.client.fetch_text(url, headers)
        pl = parse_playlist(text, url); hls_supported(pl)
        if pl.is_master:
            if not pl.variants: raise ExtractionError("HLS master playlist has no variants")
            best = max(pl.variants, key=lambda v: v.bandwidth or 0)
            return self._download_hls(best.uri, dest, headers, opts)
        if not pl.segments: raise ExtractionError("HLS media playlist has no segments")
        jobs = []  # (url, byte_range) in order; init segment first when present
        if pl.init_segment: jobs.append((pl.init_segment, None))
        for seg in pl.segments:
            if not seg.uri: raise DownloadError("HLS segment without URI (e.g. discontinuity data) is not supported")
            jobs.append((seg.uri, seg.byte_range))
        part = dest.with_name(dest.name + ".part")
        def fetch(job): return self._fetch_segment(job[0], headers, job[1])
        written = 0
        with part.open("wb") as fh:
            threads = max(1, int(opts.threads or 1))
            if threads == 1:
                blobs = (fetch(j) for j in jobs)
                for blob in blobs:
                    fh.write(blob); written += len(blob); self._progress(opts, written, None)
            else:
                with ThreadPoolExecutor(max_workers=threads) as pool:
                    for blob in pool.map(fetch, jobs):  # map preserves order
                        fh.write(blob); written += len(blob); self._progress(opts, written, None)
        os.replace(part, dest)
        return written

    def _download_dash(self, candidate: MediaCandidate, dest: Path, headers: dict, opts: DownloadOptions) -> int:
        text, _ = self.client.fetch_text(candidate.url, headers)
        man = parse_mpd(text, candidate.url); dash_supported(man)
        rep_id = (candidate.format_id or "").removeprefix("dash-")
        rep = None
        if rep_id:
            match = [r for r in man.representations if r.id == rep_id]
            rep = match[0] if match else None
        if rep is None: rep = choose_representation(man.representations, "best")
        urls = ([rep.initialization_url] if rep.initialization_url else []) + list(rep.segment_urls)
        if not urls: raise ExtractionError("DASH representation has no segments to download")
        part = dest.with_name(dest.name + ".part"); written = 0
        with part.open("wb") as fh:
            for u in urls:
                data, _ = self.client.fetch_bytes(u, headers)
                fh.write(data); written += len(data); self._progress(opts, written, None)
        os.replace(part, dest)
        return written
