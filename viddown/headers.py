"""User-Agent presets, custom headers, and cookies.txt (user's own export)."""
from __future__ import annotations
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from .errors import ValidationError

USER_AGENTS = {
    "browser": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "chrome-windows": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "firefox": "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0",
    "safari": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
}
DEFAULT_USER_AGENT = USER_AGENTS["browser"]

def parse_header(text: str) -> tuple[str, str]:
    if ":" not in text: raise ValidationError(f"header must look like 'Name: value', got {text!r}")
    name, value = text.split(":", 1); name, value = name.strip(), value.strip()
    if not name or any(c in name for c in " \t\r\n:"): raise ValidationError(f"invalid header name: {name!r}")
    if "\r" in value or "\n" in value: raise ValidationError("header value contains control characters")
    return name, value

def parse_headers(items) -> dict:
    out = {}
    for item in items or []:
        k, v = parse_header(item); out[k] = v
    return out

@dataclass
class Cookie:
    name: str; value: str; domain: str = ""; path: str = "/"; secure: bool = False; expires: int = 0
    def applies_to(self, url: str, now: float | None = None) -> bool:
        p = urlparse(url); host = (p.hostname or "").lower()
        dom = self.domain.lower().lstrip(".")
        if dom and host != dom and not host.endswith("."+dom): return False
        if not p.path.startswith(self.path or "/"): return False
        if self.secure and p.scheme != "https": return False
        if self.expires and self.expires < (time.time() if now is None else now): return False
        return True

def load_cookies_txt(path) -> list[Cookie]:
    """Parse Netscape cookies.txt that the user exported from their own browser."""
    try: lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc: raise ValidationError(f"could not read cookies file {path}: {exc}") from exc
    cookies = []
    for line in lines:
        line = line.strip()
        if not line: continue
        http_only = line.startswith("#HttpOnly_")
        if line.startswith("#") and not http_only: continue
        if http_only: line = line[len("#HttpOnly_"):]
        parts = line.split("\t")
        if len(parts) < 7: continue  # tolerate/hand-skip malformed rows
        domain, _tailmatch, cpath, secure, expires, name, value = parts[:7]
        try: exp = int(expires)
        except ValueError: exp = 0
        cookies.append(Cookie(name=name, value=value, domain=domain, path=cpath or "/", secure=(secure.upper()=="TRUE"), expires=exp))
    return cookies

def cookie_header(cookies, url: str) -> str:
    pairs = [f"{c.name}={c.value}" for c in cookies if c.applies_to(url)]
    return "; ".join(pairs)
