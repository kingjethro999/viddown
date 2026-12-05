"""Human progress bar on stderr (throttled; disabled with --quiet/--no-progress)."""
from __future__ import annotations
import sys, time

def format_bytes(n: float) -> str:
    n = float(n or 0)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or unit == "TiB": return f"{n:.0f} {unit}" if unit=="B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TiB"

def format_speed(bytes_per_sec: float) -> str: return format_bytes(bytes_per_sec)+"/s"

def format_eta(seconds: float | None) -> str:
    if seconds is None or seconds < 0 or seconds == float("inf"): return "?"
    s = int(seconds)
    return f"{s//3600}:{(s%3600)//60:02d}:{s%60:02d}" if s >= 3600 else f"{s//60:02d}:{s%60:02d}"

class Progress:
    def __init__(self, enabled: bool = True, stream=None, min_interval: float = 0.15):
        self.enabled = enabled; self.stream = stream or sys.stderr
        self.min_interval = min_interval; self._start = time.monotonic(); self._last = 0.0
    def update(self, downloaded: int, total: int | None = None) -> None:
        if not self.enabled: return
        now = time.monotonic()
        if now - self._last < self.min_interval and downloaded != total: return
        self._last = now
        elapsed = max(now - self._start, 0.001); speed = downloaded/elapsed
        if total:
            pct = min(100.0, 100.0*downloaded/total); filled = int(pct/100*20)
            bar = "#"*filled + "-"*(20-filled)
            eta = (total-downloaded)/speed if speed else None
            line = f"[{bar}] {pct:5.1f}% of {format_bytes(total)} at {format_speed(speed)} ETA {format_eta(eta)}"
        else:
            line = f"{format_bytes(downloaded)} at {format_speed(speed)}"
        self.stream.write("\r"+line+" "); self.stream.flush()
    def finish(self, message: str = "") -> None:
        if not self.enabled: return
        self.stream.write("\r"+(" "*80)+"\r")
        if message: self.stream.write(message+"\n")
        self.stream.flush()
