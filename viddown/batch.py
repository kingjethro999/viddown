"""Batch downloads: queue model (persisted JSON) + concurrent runner.

Used by --batch-file/--from-queue CLI runs and by the --tui queue screen.
"""
from __future__ import annotations
import json, os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from .errors import ValidationError, VidDownError
from .models import DownloadResult
from .urlutil import validate_url

STATUSES = {"queued", "fetching", "downloading", "done", "failed", "skipped"}

@dataclass
class BatchItem:
    url: str
    status: str = "queued"
    title: str | None = None
    format_id: str | None = None
    output: str | None = None
    bytes_done: int = 0
    bytes_total: int | None = None
    message: str = ""
    def __post_init__(self):
        self.url = validate_url(self.url)
        if self.status not in STATUSES: self.status = "queued"
        self.bytes_done = max(0, int(self.bytes_done or 0))
    @property
    def progress_percent(self) -> int | None:
        if self.status == "done": return 100
        if self.bytes_total and self.bytes_total > 0:
            return max(0, min(100, round(100 * self.bytes_done / self.bytes_total)))
        return None
    def to_dict(self) -> dict:
        return {"url": self.url, "status": self.status, "title": self.title,
                "format_id": self.format_id, "output": self.output,
                "bytes_done": self.bytes_done, "bytes_total": self.bytes_total, "message": self.message}
    @classmethod
    def from_dict(cls, data: dict) -> "BatchItem":
        if not isinstance(data, dict): raise ValidationError("queue item must be a JSON object")
        return cls(url=data.get("url", ""), status=str(data.get("status") or "queued"),
                   title=data.get("title"), format_id=data.get("format_id"), output=data.get("output"),
                   bytes_done=data.get("bytes_done", 0), bytes_total=data.get("bytes_total"), message=str(data.get("message") or ""))

def parse_batch_text(text: str) -> list[str]:
    urls = []
    for lineno, raw in enumerate(str(text).splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"): continue
        try: urls.append(validate_url(line))
        except ValidationError as exc: raise ValidationError(f"batch line {lineno}: {exc}") from exc
    return urls

def parse_batch_file(path) -> list[str]:
    try: text = Path(path).read_text(encoding="utf-8")
    except OSError as exc: raise ValidationError(f"could not read batch file {path}: {exc}") from exc
    return parse_batch_text(text)

class BatchQueue:
    def __init__(self, items: list[BatchItem] | None = None):
        self.items: list[BatchItem] = list(items or [])
    def __len__(self): return len(self.items)
    def __iter__(self): return iter(self.items)
    def urls(self) -> list[str]: return [i.url for i in self.items]
    def add(self, url: str, title: str | None = None) -> tuple[BatchItem, bool]:
        """Add (or return existing). Returns (item, was_new)."""
        url = validate_url(url)
        for item in self.items:
            if item.url == url: return item, False
        item = BatchItem(url, title=title); self.items.append(item); return item, True
    def add_many(self, urls) -> tuple[int, int]:
        added = dup = 0
        for u in urls:
            _i, is_new = self.add(u); added += int(is_new); dup += int(not is_new)
        return added, dup
    def remove_at(self, index: int) -> BatchItem:
        if not 0 <= index < len(self.items): raise ValidationError(f"queue index out of range: {index}")
        return self.items.pop(index)
    def move(self, index: int, new_index: int) -> None:
        if not (0 <= index < len(self.items) and 0 <= new_index < len(self.items)):
            raise ValidationError("queue move index out of range")
        self.items.insert(new_index, self.items.pop(index))
    def clear_completed(self) -> int:
        before = len(self.items)
        self.items = [i for i in self.items if i.status not in ("done", "skipped")]
        return before - len(self.items)
    def clear_failed(self) -> int:
        before = len(self.items)
        self.items = [i for i in self.items if i.status != "failed"]
        return before - len(self.items)
    def counts(self) -> dict:
        out = {s: 0 for s in STATUSES}
        for i in self.items: out[i.status] = out.get(i.status, 0) + 1
        return out
    def overall_percent(self) -> int:
        if not self.items: return 0
        finished = sum(1 for i in self.items if i.status in ("done", "skipped", "failed"))
        return round(100 * finished / len(self.items))
    def to_dict(self) -> dict: return {"version": 1, "items": [i.to_dict() for i in self.items]}
    @classmethod
    def from_dict(cls, data: dict) -> "BatchQueue":
        if not isinstance(data, dict) or not isinstance(data.get("items"), list):
            raise ValidationError("queue file must be an object with an 'items' list")
        return cls([BatchItem.from_dict(x) for x in data["items"]])
    def save(self, path) -> Path:
        p = Path(path); p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")
        try: os.chmod(tmp, 0o600)
        except OSError: pass
        os.replace(tmp, p)
        return p
    @classmethod
    def load(cls, path) -> "BatchQueue":
        p = Path(path)
        if not p.is_file(): return cls()
        try: data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc: raise ValidationError(f"could not read queue file {p}: {exc}") from exc
        return cls.from_dict(data)

def _apply_result(item: BatchItem, result: DownloadResult) -> None:
    item.bytes_done = max(item.bytes_done, int(result.bytes_downloaded or 0))
    if result.path is not None: item.output = str(result.path)
    if result.message: item.message = result.message
    if result.format_id and not item.format_id: item.format_id = result.format_id
    item.status = {"downloaded": "done", "skipped": "skipped", "simulated": "done", "error": "failed"}.get(result.status, "failed" if result.status == "error" else item.status)

def run_batch(items: list[BatchItem], processor, workers: int = 1, on_item=None) -> list[DownloadResult]:
    """Run processor(item)->DownloadResult over items, preserving input order.

    Processor exceptions (VidDownError or anything else) become failed items,
    never abort the batch. on_item(item, result) fires in completion order
    and must be thread-safe when workers > 1.
    """
    def handle(item: BatchItem) -> DownloadResult:
        if item.status not in ("done", "skipped"):
            item.status = "fetching"
        try:
            result = processor(item)
        except VidDownError as exc:
            result = DownloadResult(item.url, None, "error", 0, str(exc), item.format_id)
        except Exception as exc:  # keep the batch alive on unexpected errors
            result = DownloadResult(item.url, None, "error", 0, f"{type(exc).__name__}: {exc}", item.format_id)
        _apply_result(item, result)
        if on_item is not None: on_item(item, result)
        return result
    if workers and int(workers) > 1 and len(items) > 1:
        with ThreadPoolExecutor(max_workers=int(workers)) as pool:
            return list(pool.map(handle, items))
    return [handle(i) for i in items]
