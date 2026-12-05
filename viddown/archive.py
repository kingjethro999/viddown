"""Download archive: remember finished URLs so re-runs can skip them."""
from __future__ import annotations
import os
from pathlib import Path

def archive_key(url: str, format_id: str | None = None) -> str:
    return f"{url} {format_id}" if format_id else str(url)

class DownloadArchive:
    def __init__(self, path):
        self.path = Path(path); self._keys: set[str] | None = None
    def _load(self) -> set[str]:
        if self._keys is None:
            try: self._keys = {line.strip() for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()}
            except FileNotFoundError: self._keys = set()
            except OSError: self._keys = set()
        return self._keys
    def __contains__(self, key: str) -> bool: return key in self._load()
    def contains_url(self, url: str, format_id: str | None = None) -> bool:
        return archive_key(url, format_id) in self._load()
    def record(self, url: str, format_id: str | None = None) -> None:
        key = archive_key(url, format_id)
        if key in self._load(): return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh: fh.write(key+"\n")
        try: os.chmod(self.path, 0o600)
        except OSError: pass
        self._keys.add(key)
