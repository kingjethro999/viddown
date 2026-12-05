"""VidDown CLI (yt-dlp-style flags). Examples in README/docs/usage.md.

Only publicly accessible media is downloaded. VidDown never bypasses DRM,
paywalls, or login walls; see docs/limitations-and-ethics.md.
"""
from __future__ import annotations
import argparse, json, re, sys, time
from pathlib import Path
from . import __version__
from .client import HttpClient
from .config import build_config
from .downloader import DownloadOptions, Downloader, select_candidates
from .errors import DownloadError, ValidationError, VidDownError
from .ffmpeg import extract_audio
from .headers import USER_AGENTS, load_cookies_txt, parse_headers
from .info import format_candidates, resolve_url_media
from .naming import sanitize_filename, unique_path
from .progress import Progress
from .urlutil import validate_url

_SIZE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(B|K|M|G|T|KiB|MiB|GiB|TiB)?$", re.I)

def parse_size(text: str) -> int:
    m = _SIZE_RE.match(str(text).strip())
    if not m: raise ValidationError(f"invalid size {text!r} (e.g. 500K, 10M, 1GiB)")
    value = float(m.group(1)); unit = (m.group(2) or "B").lower().rstrip("b")
    mult = {"": 1, "k": 1024, "m": 1024**2, "g": 1024**3, "t": 1024**4}.get(unit, 1)
    return int(value * mult)

def resolve_user_agent(value: str | None) -> str | None:
    if value is None: return None
    if value in USER_AGENTS: return USER_AGENTS[value]
    if "/" in value and " " in value: return value  # literal UA string
    raise ValidationError(f"unknown --user-agent preset {value!r}; choose {sorted(USER_AGENTS)} or pass a full UA string")

def gather_urls(args) -> list[str]:
    urls = list(args.urls or [])
    if getattr(args, "batch_file", None):
        try: lines = Path(args.batch_file).read_text(encoding="utf-8").splitlines()
        except OSError as exc: raise ValidationError(f"could not read batch file {args.batch_file}: {exc}") from exc
        for line in lines:
            line = line.strip()
            if line and not line.startswith("#"): urls.append(line)
    if getattr(args, "urls_from_stdin", False):
        for line in sys.stdin.read().splitlines():
            line = line.strip()
            if line and not line.startswith("#"): urls.append(line)
    return [validate_url(u) for u in urls]

def _download_subtitles(info, client, opts: DownloadOptions, args, multi: bool) -> None:
    for cand in info.candidates:
        if cand.kind != "subtitle": continue
        data, _ = client.fetch_bytes(cand.url, info.headers)
        stem = sanitize_filename(cand.title or info.title or "subtitle", restrict=args.restrict_filenames)
        lang = sanitize_filename(cand.language or "und", restrict=True)
        ext = cand.ext or "vtt"
        dest = Path(opts.output_dir) / f"{stem} ({lang}).{ext}"
        dest = unique_path(dest, overwrite=args.force)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if not args.quiet: print(f"[{cand.format_id}] Downloaded subtitles -> {dest}")

def process_url(url: str, client, downloader: Downloader, args, cfg) -> int:
    try:
        info = resolve_url_media(url, client)
        # EXTRA-AFTER-RESOLVE
        if args.dump_json:
            print(json.dumps(info.to_dict(), indent=2)); return 0
        if getattr(args, "write_info_json", False):
            stem = sanitize_filename(info.title or "info", restrict=args.restrict_filenames)
            out = Path(cfg.output_dir or args.output_dir or ".") / f"{stem}.info.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(info.to_dict(), indent=2) + "\n", encoding="utf-8")
            if not args.quiet: print(f"Writing info to {out}")
        if args.list_formats or args.simulate:
            print(format_candidates(info)); return 0 if args.list_formats else 0
        choice = "all" if args.all else args.format
        candidates = select_candidates(info, choice)
        output_dir = args.output_dir or cfg.output_dir or "."
        from .archive import DownloadArchive
        archive = DownloadArchive(args.download_archive) if getattr(args, "download_archive", None) else None
        for idx, cand in enumerate(candidates, 1):
            progress = Progress(enabled=not args.quiet and not getattr(args, "no_progress", False))
            opts = DownloadOptions(output_dir=output_dir, output_template=args.output,
                overwrite=args.force, resume=not args.no_resume, restrict_filenames=args.restrict_filenames,
                threads=args.threads, archive=archive, progress=progress.update, quiet=args.quiet,
                max_filesize=getattr(args, "max_filesize", None), min_filesize=getattr(args, "min_filesize", None))
            result = downloader.download(cand, info, opts, index=idx)
            progress.finish()
            if result.status == "skipped":
                if not args.quiet: print(f"[{cand.format_id}] Skipped (archive): {cand.url}")
                continue
            if not args.quiet: print(f"[{cand.format_id}] Downloaded -> {result.path} ({result.bytes_downloaded} bytes)")
            # EXTRA-AFTER-DOWNLOAD
            if getattr(args, "sleep_interval", 0):
                time.sleep(float(args.sleep_interval))
        if getattr(args, "write_subs", False):
            class _O: pass
            o = _O(); o.output_dir = output_dir
            _download_subtitles(info, client, o, args, len(candidates) > 1)
        return 0
    except VidDownError as exc:
        print(f"ERROR: {exc}", file=sys.stderr); return 1
