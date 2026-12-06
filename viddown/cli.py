"""VidDown CLI (yt-dlp-style flags). Examples in README/docs/usage.md.

Only publicly accessible media is downloaded. VidDown never bypasses DRM,
paywalls, or login walls; see docs/limitations-and-ethics.md.
"""
from __future__ import annotations
import argparse, copy, json, re, shlex, subprocess, sys, threading, time
from datetime import datetime, timezone
from pathlib import Path
from . import __version__
from .batch import BatchItem, BatchQueue, run_batch
from .client import HttpClient
from .config import build_config, config_dir
from .downloader import DownloadOptions, Downloader, select_candidates
from .errors import DownloadError, ValidationError, VidDownError
from .ffmpeg import convert_subtitle, embed_subtitles, extract_audio
from .headers import USER_AGENTS, load_cookies_txt, parse_headers
from .info import format_candidates, resolve_url_media
from .models import DownloadResult
from .naming import sanitize_filename, unique_path
from .progress import Progress
from .urlutil import validate_url

_SIZE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*(B|K|M|G|T|KiB|MiB|GiB|TiB)?$", re.I)

def parse_size(text: str) -> int:
    m = _SIZE_RE.match(str(text).strip())
    if not m: raise ValidationError(f"invalid size {text!r} (e.g. 500K, 10M, 1GiB)")
    value = float(m.group(1)); unit = (m.group(2) or "B").lower()
    if unit.endswith("ib"): unit = unit[:-2]
    elif unit.endswith("b"): unit = unit[:-1]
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

def parse_index_spec(spec: str, total: int) -> list[int]:
    indices = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part: continue
        if "-" in part:
            lo_s, _, hi_s = part.partition("-")
            try: lo, hi = int(lo_s), int(hi_s)
            except ValueError: raise ValidationError(f"invalid --playlist-items range {part!r}") from None
            if lo < 1 or hi < lo: raise ValidationError(f"invalid --playlist-items range {part!r}")
            indices.extend(range(lo, hi+1))
        else:
            try: indices.append(int(part))
            except ValueError: raise ValidationError(f"invalid --playlist-items item {part!r}") from None
    out = [i for i in indices if 1 <= i <= total]
    if not out: raise ValidationError(f"--playlist-items {spec!r} selects nothing (1..{total} available)")
    return out

def _download_subtitles(info, client, opts: DownloadOptions, args, multi: bool) -> list:
    written = []
    langs = None
    if getattr(args, "sub_langs", None):
        langs = {s.strip() for s in args.sub_langs.split(",") if s.strip()}
    for cand in info.candidates:
        if cand.kind != "subtitle": continue
        if langs is not None and (cand.language or "und") not in langs: continue
        data, _ = client.fetch_bytes(cand.url, info.headers)
        stem = sanitize_filename(cand.title or info.title or "subtitle", restrict=args.restrict_filenames)
        lang = sanitize_filename(cand.language or "und", restrict=True)
        ext = cand.ext or "vtt"
        dest = Path(opts.output_dir) / f"{stem} ({lang}).{ext}"
        dest = unique_path(dest, overwrite=args.force)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if getattr(args, "convert_subs", None):
            target = dest.with_suffix("." + args.convert_subs)
            if target != dest:
                convert_subtitle(dest, target, args.convert_subs)
                dest.unlink(); dest = target
        written.append(dest)
        if not args.quiet: print(f"[{cand.format_id}] Downloaded subtitles -> {dest}")
    return written

def _download_thumbnails(info, client, output_dir: str, args) -> None:
    for cand in info.candidates:
        if cand.kind != "image": continue
        data, _ = client.fetch_bytes(cand.url, info.headers)
        stem = sanitize_filename(cand.title or info.title or "thumbnail", restrict=args.restrict_filenames)
        dest = Path(output_dir) / f"{stem}.{cand.ext or 'jpg'}"
        dest = unique_path(dest, overwrite=args.force)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        if not args.quiet: print(f"[{cand.format_id}] Downloaded thumbnail -> {dest}")

def process_url(url: str, client, downloader: Downloader, args, cfg, progress_callback=None, results=None) -> int:
    try:
        info = resolve_url_media(url, client)
        _title = info.title or ""
        if getattr(args, "match_title", None) and not re.search(args.match_title, _title):
            if not args.quiet: print(f"Skipping (title does not match --match-title): {url}")
            return 0
        if getattr(args, "reject_title", None) and re.search(args.reject_title, _title):
            if not args.quiet: print(f"Skipping (--reject-title): {url}")
            return 0
        if getattr(args, "match_filter", None):
            from .filters import filter_candidates as _mf
            media = [c for c in info.candidates if c.kind != "subtitle"]
            subs = [c for c in info.candidates if c.kind == "subtitle"]
            info.candidates = _mf(media, args.match_filter, info.title) + subs
        # EXTRA-AFTER-RESOLVE
        if getattr(args, "list_subs", False):
            subs = [c for c in info.candidates if c.kind == "subtitle"]
            if not subs: print("No subtitles found.")
            for c in subs: print(f"{c.format_id} {c.language or 'und'} {c.ext or '-'} {c.url}")
            return 0
        for tmpl in (getattr(args, "print_templates", None) or []):
            fields = {"title": info.title or "", "id": (info.candidates[0].format_id if info.candidates else ""),
                      "ext": (info.candidates[0].ext if info.candidates else "") or "", "index": 1,
                      "kind": (info.candidates[0].kind if info.candidates else ""), "url": info.webpage_url,
                      "width": (info.candidates[0].width if info.candidates else "") or "",
                      "height": (info.candidates[0].height if info.candidates else "") or ""}
            from .naming import expand_template as _expand
            print(_expand(tmpl, fields, sanitize=False))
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
        if getattr(args, "playlist_items", None):
            media = [c for c in info.candidates if c.kind != "subtitle"] or list(info.candidates)
            candidates = [media[i-1] for i in parse_index_spec(args.playlist_items, len(media))]
        else:
            candidates = select_candidates(info, choice)
        output_dir = args.output_dir or cfg.output_dir or "."
        from .archive import DownloadArchive
        archive = DownloadArchive(args.download_archive) if getattr(args, "download_archive", None) else None
        media_results = []
        for idx, cand in enumerate(candidates, 1):
            progress = Progress(enabled=not args.quiet and not getattr(args, "no_progress", False)) if progress_callback is None else None
            opts = DownloadOptions(output_dir=output_dir, output_template=args.output,
                overwrite=args.force, resume=not args.no_resume, restrict_filenames=args.restrict_filenames,
                threads=args.threads, archive=archive, progress=(progress_callback or progress.update), quiet=args.quiet, chunk_size=getattr(args, 'buffer_size', None) or 65536,
                max_filesize=getattr(args, "max_filesize", None), min_filesize=getattr(args, "min_filesize", None), rate_limit=getattr(args, "rate_limit", None))
            result = downloader.download(cand, info, opts, index=idx)
            if progress is not None: progress.finish()
            if result.status == "skipped":
                if not args.quiet: print(f"[{cand.format_id}] Skipped (archive): {cand.url}")
                if getattr(args, "break_on_existing", False): return 0
                continue
            if not args.quiet: print(f"[{cand.format_id}] Downloaded -> {result.path} ({result.bytes_downloaded} bytes)")
            media_results.append(result)
            final_path = result.path
            # EXTRA-AFTER-DOWNLOAD
            if getattr(args, "exec_cmd", None) and final_path is not None:
                cmd = shlex.split(args.exec_cmd.replace("{}", str(final_path)))
                proc = subprocess.run(cmd)
                if proc.returncode != 0:
                    print(f"WARNING: --exec command exited {proc.returncode}: {args.exec_cmd}", file=sys.stderr)
            if getattr(args, "extract_audio", False) and result.path is not None:
                audio_dest = result.path.with_suffix("." + args.audio_format.lower().lstrip("."))
                extract_audio(result.path, audio_dest, args.audio_format, quality=getattr(args, 'audio_quality', None))
                final_path = audio_dest
                if not args.quiet: print(f"[{cand.format_id}] Extracted audio -> {audio_dest}")
                if not args.keep_video:
                    try: result.path.unlink()
                    except OSError: pass
            if getattr(args, "max_downloads", None) and idx >= args.max_downloads:
                break
            if results is not None:
                try: _sz = final_path.stat().st_size if final_path is not None else result.bytes_downloaded
                except OSError: _sz = result.bytes_downloaded
                results.append(DownloadResult(result.url, final_path, result.status, _sz, result.message, result.format_id))
            if getattr(args, "sleep_interval", 0):
                time.sleep(float(args.sleep_interval))
        if getattr(args, "write_thumbnail", False):
            _download_thumbnails(info, client, output_dir, args)
        if getattr(args, "write_subs", False) or getattr(args, "embed_subs", False):
            class _O: pass
            o = _O(); o.output_dir = output_dir
            sub_paths = _download_subtitles(info, client, o, args, len(candidates) > 1)
            if getattr(args, "embed_subs", False) and media_results and sub_paths and media_results[0].path is not None:
                src = media_results[0].path
                dest = src.with_name(f"{src.stem} [subbed].mp4")
                embed_subtitles(src, sub_paths[0], dest)
                if not args.quiet: print(f"Embedded subtitles -> {dest}")
        return 0
    except VidDownError as exc:
        print(f"ERROR: {exc}", file=sys.stderr); return 1

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="viddown", description="Download publicly accessible direct/HLS/DASH media from a URL (yt-dlp-style). No DRM/paywall bypass.")
    p.add_argument("--version", action="version", version=f"viddown {__version__}")
    p.add_argument("urls", nargs="*", help="http(s) URL(s) to download")
    p.add_argument("-F", "--list-formats", action="store_true", help="list available formats and exit")
    p.add_argument("-j", "--dump-json", action="store_true", help="print media info as JSON and exit")
    p.add_argument("-s", "--simulate", action="store_true", help="print formats without downloading")
    p.add_argument("-f", "--format", default="best", help="best|worst|bestaudio|worstaudio|all|<index>|<format-id> (default: best)")
    p.add_argument("--all", action="store_true", help="download every format (same as -f all)")
    p.add_argument("-o", "--output", default=None, help="output template, e.g. '%%(title)s.%%(ext)s' (fields: title,id,ext,index,kind,width,height)")
    p.add_argument("-P", "--output-dir", "--paths", dest="output_dir", default=None, help="output directory")
    p.add_argument("--restrict-filenames", action="store_true", help="ASCII-only filenames")
    p.add_argument("--force", action="store_true", help="overwrite existing files")
    p.add_argument("--no-resume", action="store_true", help="do not resume .part downloads")
    p.add_argument("--no-progress", action="store_true", help="hide progress bar")
    p.add_argument("-q", "--quiet", action="store_true", help="quiet (errors still shown)")
    p.add_argument("--batch-file", default=None, help="file with one URL per line (# comments allowed)")
    p.add_argument("--urls-from-stdin", action="store_true", help="read URLs from stdin")
    p.add_argument("--user-agent", default=None, help="preset (browser|chrome-windows|firefox|safari) or full UA string")
    p.add_argument("--referer", default=None, help="custom Referer header")
    p.add_argument("--add-header", action="append", default=[], help="'Name: value' (repeatable)")
    p.add_argument("--cookies", default=None, help="cookies.txt exported from YOUR browser")
    p.add_argument("--proxy", default=None, help="http(s) proxy URL")
    p.add_argument("--timeout", type=float, default=None, help="socket timeout seconds")
    p.add_argument("--retries", type=int, default=None, help="connection retries")
    p.add_argument("--threads", type=int, default=4, help="segment download threads for HLS (default 4)")
    p.add_argument("--download-archive", default=None, help="file recording completed downloads to skip")
    p.add_argument("--write-info-json", action="store_true", help="write <title>.info.json alongside")
    p.add_argument("--write-subs", action="store_true", help="download subtitle tracks found on pages")
    p.add_argument("--convert-subs", default=None, choices=["srt", "vtt", "ass"], help="convert downloaded subtitles to this format (ffmpeg)")
    p.add_argument("--list-subs", action="store_true", help="list subtitle tracks and exit")
    p.add_argument("--sub-langs", default=None, help="only these subtitle languages, comma-separated (e.g. en,fr)")
    p.add_argument("--write-thumbnail", action="store_true", help="download the page thumbnail (og:image) alongside")
    p.add_argument("--extract-audio", action="store_true", help="convert downloaded media to audio with ffmpeg")
    p.add_argument("--audio-format", default="mp3", help="mp3|m4a|aac|wav|opus|flac (default mp3)")
    p.add_argument("--audio-quality", type=int, default=None, help="audio quality 0 (best) .. 10 for mp3/opus extraction")
    p.add_argument("--keep-video", action="store_true", help="keep source file after --extract-audio")
    p.add_argument("--embed-subs", action="store_true", help="embed downloaded subtitles into the video with ffmpeg (implies --write-subs)")
    p.add_argument("--exec", dest="exec_cmd", default=None, metavar="CMD", help="run CMD after each download; {} is replaced by the file path")
    p.add_argument("--buffer-size", default=None, help="download chunk size, e.g. 8K or 1M")
    p.add_argument("--retry-sleep", type=float, default=None, help="seconds between retries (exp. backoff from this base)")
    p.add_argument("--no-check-certificate", action="store_true", help="do not verify TLS certificates (insecure; only for your own testing)")
    p.add_argument("--sleep-interval", type=float, default=0.0, help="seconds to sleep between downloads")
    p.add_argument("--match-title", default=None, help="only download if title matches this regex")
    p.add_argument("--reject-title", default=None, help="skip if title matches this regex")
    p.add_argument("--match-filter", default=None, help="keep candidates matching e.g. 'duration < 60 & ext = mp4'")
    p.add_argument("--playlist-items", default=None, help="candidate indices to download, e.g. '1,3-5' (overrides --format)")
    p.add_argument("--max-downloads", type=int, default=None, help="stop after N successful downloads for this URL")
    p.add_argument("--break-on-existing", action="store_true", help="stop this URL at the first archive/existing skip")
    p.add_argument("--max-filesize", default=None, help="abort direct downloads larger than this (e.g. 10M)")
    p.add_argument("--min-filesize", default=None, help="skip direct downloads smaller than this (e.g. 100K)")
    p.add_argument("--config", default=None, help="config file path (default: XDG config)")
    p.add_argument("--ignore-config", action="store_true", help="ignore config file")
    p.add_argument("--doctor", action="store_true", help="diagnose environment and exit")
    p.add_argument("--completion", choices=["bash", "zsh", "powershell"], default=None, help="print shell completion script and exit")
    p.add_argument("--rate-limit", default=None, help="max download speed, e.g. 500K or 2M (bytes/sec)")
    p.add_argument("--print", dest="print_templates", action="append", default=[], metavar="TEMPLATE", help="print template fields (repeatable), e.g. '%%(title)s'")
    p.add_argument("--batch-concurrent", type=int, default=1, help="download this many URLs concurrently (default 1)")
    p.add_argument("--batch-log", default=None, help="append one JSON line per URL (result log)")
    p.add_argument("--save-queue", default=None, metavar="FILE", help="save the given URLs as a batch queue and exit")
    p.add_argument("--from-queue", default=None, metavar="FILE", help="download URLs from a saved batch queue, then update it")
    p.add_argument("--tui", action="store_true", help="open the terminal queue UI (Stacher-style: URL bar + batch queue)")
    p.add_argument("--queue-file", default=None, help="TUI queue persistence file (default: config dir/queue.json)")
    p.add_argument("--clear-queue", nargs="?", const="__default__", default=None, metavar="FILE", help="delete the saved batch queue (default file, or FILE) and exit")
    return p

def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = build_config({}, path=args.config) if not args.ignore_config else build_config({}, path="/nonexistent/viddown-no-config.toml")
        if getattr(args, "completion", None):
            from .completion import completion_for
            print(completion_for(args.completion), end="")
            return 0
        if getattr(args, "doctor", False):
            from .doctor import format_report, run_checks
            checks = run_checks()
            print(format_report(checks))
            return 1 if any(c["status"] == "fail" for c in checks) else 0
        if getattr(args, "clear_queue", None) is not None:
            if getattr(args, "tui", False):
                raise ValidationError("--clear-queue cannot be combined with --tui (press C in the TUI to clear all)")
            qpath = (config_dir() / "queue.json") if args.clear_queue == "__default__" else Path(args.clear_queue)
            if qpath.is_file():
                qpath.unlink(); print(f"Cleared queue file {qpath}")
            else:
                print(f"No queue file at {qpath} (nothing to clear)")
            return 0
        if getattr(args, "save_queue", None) and getattr(args, "from_queue", None):
            raise ValidationError("--save-queue and --from-queue cannot be used together")
        if getattr(args, "tui", False) and (getattr(args, "save_queue", None) or getattr(args, "from_queue", None)):
            raise ValidationError("--tui cannot be combined with --save-queue/--from-queue (the TUI has its own --queue-file)")
        if getattr(args, "batch_concurrent", 1) is not None and int(args.batch_concurrent) < 1:
            raise ValidationError("--batch-concurrent must be >= 1")
        queue = None
        if getattr(args, "from_queue", None):
            if args.urls or getattr(args, "batch_file", None) or getattr(args, "urls_from_stdin", False):
                raise ValidationError("--from-queue cannot be combined with URLs/--batch-file/--urls-from-stdin")
            queue = BatchQueue.load(args.from_queue)
            urls = queue.urls()
        else:
            urls = gather_urls(args)
        if not urls and not getattr(args, "tui", False):
            print("viddown: error: no URL given (pass a URL, --batch-file, --urls-from-stdin, or --from-queue)", file=sys.stderr); return 2
        if getattr(args, "save_queue", None):
            q = BatchQueue(); _added, _dup = q.add_many(urls); q.save(args.save_queue)
            print(f"Saved {len(q)} URL(s) to queue {args.save_queue}"); return 0
        headers = parse_headers(args.add_header)
        if args.referer: headers["Referer"] = args.referer
        cookies = load_cookies_txt(args.cookies or cfg.cookies) if (args.cookies or cfg.cookies) else []
        ua = resolve_user_agent(args.user_agent or cfg.user_agent)
        client = HttpClient(user_agent=ua, headers=headers, cookies=cookies,
                            proxy=args.proxy or cfg.proxy, timeout=args.timeout or cfg.timeout,
                            retries=args.retries if args.retries is not None else cfg.retries,
                            retry_delay=args.retry_sleep if getattr(args, "retry_sleep", None) is not None else 0.5,
                            insecure=bool(getattr(args, "no_check_certificate", False)))
        if getattr(args, "match_title", None): re.compile(args.match_title)
        if getattr(args, "reject_title", None): re.compile(args.reject_title)
        if getattr(args, "match_filter", None):
            from .filters import parse_filter as _pf
            _pf(args.match_filter)
        if getattr(args, "max_filesize", None): args.max_filesize = parse_size(args.max_filesize)
        if getattr(args, "min_filesize", None): args.min_filesize = parse_size(args.min_filesize)
        if getattr(args, "rate_limit", None): args.rate_limit = parse_size(args.rate_limit)
        if getattr(args, "max_downloads", None) is not None and int(args.max_downloads) < 1:
            raise ValidationError("--max-downloads must be >= 1")
        if getattr(args, "buffer_size", None): args.buffer_size = parse_size(args.buffer_size)
        downloader = Downloader(client)
        if getattr(args, "tui", False):
            from .tui import FORMATS as _TUI_FORMATS, TuiState, run_tui
            qpath = Path(args.queue_file) if getattr(args, "queue_file", None) else (config_dir() / "queue.json")
            tui_queue = BatchQueue.load(qpath); tui_queue.add_many(urls)
            tui_state = TuiState(queue=tui_queue, output_dir=args.output_dir or cfg.output_dir or ".",
                                 format_choice=args.format if args.format in _TUI_FORMATS else "best",
                                 concurrent=int(getattr(args, "batch_concurrent", 1) or 1),
                                 message=f"{len(tui_queue.items)} item(s) in queue — paste a URL or press Enter to download.")
            def _download_one(item, progress_cb):
                ns = copy.copy(args)
                ns.format = tui_state.format_choice; ns.all = False
                ns.output_dir = tui_state.output_dir; ns.output = None
                ns.quiet = True; ns.no_progress = True
                ns.playlist_items = None; ns.match_title = None; ns.reject_title = None; ns.match_filter = None
                ns.dump_json = False; ns.list_formats = False; ns.simulate = False; ns.list_subs = False
                collected = []
                code = process_url(item.url, client, downloader, ns, cfg, progress_callback=progress_cb, results=collected)
                if collected:
                    _r = collected[-1]
                    if _r.path is not None: item.output = str(_r.path)
                    if _r.bytes_downloaded: item.bytes_done = _r.bytes_downloaded; item.bytes_total = _r.bytes_downloaded
                    if _r.format_id: item.format_id = _r.format_id
                return code
            run_tui(tui_state, _download_one, queue_file=qpath)
            return 0
        items = queue.items if queue is not None else [BatchItem(u) for u in urls]
        def _proc(item):
            code = process_url(item.url, client, downloader, args, cfg)
            return DownloadResult(item.url, None, "downloaded" if code == 0 else "error", 0, "" if code == 0 else "failed (see error output above)", item.format_id)
        _log_lock = threading.Lock()
        def _on_item(item, result):
            if getattr(args, "batch_log", None):
                rec = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       "url": item.url, "status": item.status, "exit_code": 0 if result.status != "error" else 1}
                with _log_lock:  # concurrent workers must not race appends (esp. Windows)
                    with open(args.batch_log, "a", encoding="utf-8") as fh: fh.write(json.dumps(rec) + "\n")
        results = run_batch(items, _proc, workers=int(getattr(args, "batch_concurrent", 1) or 1), on_item=_on_item)
        if queue is not None: queue.save(args.from_queue)
        return 1 if any(r.status == "error" for r in results) else 0
    except VidDownError as exc:
        print(f"viddown: error: {exc}", file=sys.stderr); return 2
    except BrokenPipeError:
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
