"""`viddown --doctor`: environment diagnostics (no network, no telemetry)."""
from __future__ import annotations
import sys
from .ffmpeg import find_ffmpeg
from .config import default_config_path, load_config

def run_checks() -> list[dict]:
    checks = []
    def add(name, status, detail): checks.append({"name": name, "status": status, "detail": detail})
    py = sys.version_info
    add("python", "ok" if py >= (3, 10) else "fail", f"{py.major}.{py.minor}.{py.micro} (>= 3.10 required)")
    ffmpeg = find_ffmpeg()
    add("ffmpeg", "ok" if ffmpeg else "warn", ffmpeg or "not found (only needed for --extract-audio/--embed-subs)")
    cfg_path = default_config_path()
    try:
        cfg = load_config()
        add("config", "ok", f"{cfg_path} ({len(cfg)} key(s) loaded)" if cfg_path.is_file() else f"no config file at {cfg_path} (defaults in use)")
    except Exception as exc:
        add("config", "fail", str(exc))
    return checks

def format_report(checks) -> str:
    marks = {"ok": "OK ", "warn": "WARN", "fail": "FAIL"}
    lines = [f"[{marks.get(c['status'], '?')}] {c['name']}: {c['detail']}" for c in checks]
    lines.append("Note: VidDown downloads publicly accessible media only; it does not bypass DRM/paywalls/login walls.")
    return "\n".join(lines)
