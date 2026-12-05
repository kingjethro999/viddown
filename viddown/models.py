"""Data models for discovered media and download outcomes."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

KINDS = {"video", "audio", "subtitle", "playlist", "image", "unknown"}

@dataclass
class MediaCandidate:
    url: str
    kind: str = "video"
    title: Optional[str] = None
    ext: Optional[str] = None
    format_id: Optional[str] = None
    protocol: Optional[str] = None  # https, m3u8_native, http_dash...
    width: Optional[int] = None
    height: Optional[int] = None
    tbr: Optional[float] = None     # bits per second (playlist bandwidth)
    mime_type: Optional[str] = None
    duration: Optional[float] = None
    source: str = "direct"          # direct|page|meta|playlist|regex
    language: Optional[str] = None  # subtitles
    def __post_init__(self):
        if self.kind not in KINDS: self.kind = "unknown"
        if self.ext: self.ext = self.ext.lower().lstrip(".")
    def to_dict(self) -> dict:
        return {"url": self.url, "kind": self.kind, "title": self.title, "ext": self.ext,
                "format_id": self.format_id, "protocol": self.protocol, "width": self.width,
                "height": self.height, "tbr": self.tbr, "mime_type": self.mime_type,
                "duration": self.duration, "source": self.source, "language": self.language}

@dataclass
class DownloadResult:
    url: str
    path: Optional[Path] = None
    status: str = "downloaded"      # downloaded|skipped|simulated|error
    bytes_downloaded: int = 0
    message: str = ""
    format_id: Optional[str] = None
    def to_dict(self) -> dict:
        return {"url": self.url, "path": str(self.path) if self.path else None,
                "status": self.status, "bytes_downloaded": self.bytes_downloaded,
                "message": self.message, "format_id": self.format_id}

@dataclass
class MediaInfo:
    webpage_url: str
    title: Optional[str] = None
    candidates: list = field(default_factory=list)  # list[MediaCandidate]
    headers: dict = field(default_factory=dict)      # suggested request headers (referer/origin)
    def to_dict(self) -> dict:
        return {"webpage_url": self.webpage_url, "title": self.title,
                "headers": self.headers, "candidates": [c.to_dict() for c in self.candidates]}
