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
