"""HTTP client: headers/cookies/proxy, retries, range-aware streaming."""
from __future__ import annotations
import ssl, time, urllib.error, urllib.request
from contextlib import contextmanager
from .errors import DownloadError, ValidationError
from .headers import DEFAULT_USER_AGENT, Cookie, cookie_header
from .urlutil import validate_url

RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}

class HttpClient:
    def __init__(self, user_agent: str | None = None, headers: dict | None = None,
                 cookies: list[Cookie] | None = None, proxy: str | None = None,
                 timeout: float = 15.0, retries: int = 3, retry_delay: float = 0.5, insecure: bool = False):
        self.user_agent = user_agent or DEFAULT_USER_AGENT
        self.headers = dict(headers or {})
        self.cookies = list(cookies or [])
        self.timeout = float(timeout); self.retries = max(0, int(retries)); self.retry_delay = float(retry_delay)
        self.insecure = bool(insecure)
        handlers = []
        if self.insecure:
            handlers.append(urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
        if proxy: handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
        self._opener = urllib.request.build_opener(*handlers) if handlers else urllib.request.build_opener()

    def build_request(self, url: str, headers: dict | None = None, range_start: int = 0) -> urllib.request.Request:
        validate_url(url)
        merged = {"User-Agent": self.user_agent, **self.headers, **(headers or {})}
        ch = cookie_header(self.cookies, url) if self.cookies else ""
        if ch and not any(k.lower() == "cookie" for k in merged): merged["Cookie"] = ch
        if range_start and range_start > 0: merged["Range"] = f"bytes={int(range_start)}-"
        return urllib.request.Request(url, headers=merged, method="GET")

    def _should_retry(self, exc: BaseException, attempt: int) -> bool:
        if attempt > self.retries: return False
        if isinstance(exc, urllib.error.HTTPError): return exc.code in RETRYABLE_STATUS
        return isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError, OSError))

    def _sleep(self, attempt: int) -> None:
        if self.retry_delay: time.sleep(min(self.retry_delay * (2 ** (attempt - 1)), 30.0))

    def open(self, url: str, headers: dict | None = None, range_start: int = 0):
        """Open with retries at connection time (stream errors propagate)."""
        last = None
        for attempt in range(1, self.retries + 2):
            try:
                return self._opener.open(self.build_request(url, headers, range_start), timeout=self.timeout)
            except urllib.error.HTTPError as exc:
                last = exc
                if exc.code in (401, 403):
                    raise DownloadError(f"HTTP {exc.code} for {url} — the site refused this request (login/permission/anti-bot). VidDown does not bypass login walls; try your own --user-agent/--referer/--cookies for an account you own.") from exc
                if not self._should_retry(exc, attempt): break
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                last = exc
                if not self._should_retry(exc, attempt): break
            self._sleep(attempt)
        raise DownloadError(f"failed to fetch {url}: {last}") from last

    @contextmanager
    def stream(self, url: str, headers: dict | None = None, range_start: int = 0):
        resp = self.open(url, headers, range_start)
        try: yield resp
        finally:
            try: resp.close()
            except Exception: pass

    def fetch_bytes(self, url: str, headers: dict | None = None) -> tuple[bytes, dict]:
        with self.stream(url, headers) as resp:
            return resp.read(), response_headers(resp)

    def fetch_text(self, url: str, headers: dict | None = None) -> tuple[str, dict]:
        data, hdrs = self.fetch_bytes(url, headers)
        charset = "utf-8"
        ct = hdrs.get("content-type", "")
        for part in ct.split(";"):
            part = part.strip()
            if part.lower().startswith("charset="): charset = part.split("=", 1)[1].strip().strip('"') or "utf-8"
        return data.decode(charset, errors="replace"), hdrs

def response_headers(resp) -> dict:
    try: raw = resp.headers.items()
    except Exception: return {}
    return {k.lower(): v for k, v in raw}

def parse_content_range(value: str) -> tuple[int, int, int | None]:
    """'bytes 100-199/300' -> (100, 199, 300); total may be None for '*'."""
    try:
        unit, rng = value.strip().split(None, 1)
        if unit.lower() != "bytes": raise ValueError(value)
        start_s, rest = rng.split("-", 1); end_s, _, total_s = rest.partition("/")
        return int(start_s), int(end_s), (None if total_s.strip() == "*" else int(total_s))
    except Exception as exc:
        raise ValidationError(f"invalid Content-Range header: {value!r}") from exc
