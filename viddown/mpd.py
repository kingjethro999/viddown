"""DASH MPD parsing: representations, SegmentTemplate and SegmentList."""
from __future__ import annotations
import math, re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from .errors import ExtractionError, UnsupportedError
from .urlutil import resolve_url

def _local(tag: str) -> str: return tag.rsplit("}", 1)[-1]
def _children(el, name): return [c for c in el if _local(c.tag) == name]
def _child(el, name):
    for c in el:
        if _local(c.tag) == name: return c
    return None
def _attr(el, name, default=None):
    return el.get(name, default) if el is not None else default

_DURATION_RE = re.compile(r"^P(?:(\d+(?:\.\d+)?)Y)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)D)?(?:T(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?)?$")

def parse_duration(text: str | None) -> float | None:
    if not text: return None
    m = _DURATION_RE.match(text.strip())
    if not m: return None
    y, mo, d, h, mi, s = (float(g) if g else 0.0 for g in m.groups())
    return ((y*365 + mo*30 + d)*24 + h)*3600 + mi*60 + s

@dataclass
class Representation:
    id: str
    mime_type: str | None = None
    bandwidth: int | None = None
    width: int | None = None
    height: int | None = None
    codecs: str | None = None
    base_url: str | None = None
    initialization_url: str | None = None
    segment_urls: list = field(default_factory=list)

@dataclass
class DashManifest:
    representations: list = field(default_factory=list)
    duration: float | None = None
    encrypted: bool = False

def _template_value(template: str, rep: Representation, number: int) -> str:
    def repl(m):
        name, width = m.group(1), m.group(2)
        values = {"number": number, "bandwidth": rep.bandwidth or 0, "representationid": rep.id}
        key = name.lower()  # tolerate $BandWidth$ style casing seen in the wild
        if key not in values: raise ExtractionError(f"unsupported MPD template variable ${name}$")
        v = str(values[key])
        return v.rjust(int(width), "0") if width and key == "number" else v
    return re.sub(r"\$(Number|Bandwidth|RepresentationID)(?:%0(\d+)d)?\$", repl, template, flags=re.I)

def _segment_urls(rep_el, adapt_el, period_el, mpd_el, base_url, rep: Representation) -> None:
    # SegmentTemplate (on Representation, AdaptationSet, or Period)
    template = None
    for el in (rep_el, adapt_el, period_el):
        t = _child(el, "SegmentTemplate") if el is not None else None
        if t is not None: template = t; break
    list_el = _child(rep_el, "SegmentList")
    if list_el is None: list_el = _child(adapt_el, "SegmentList")
    # <Initialization> lives inside <SegmentList> (or directly under Representation)
    init_el = _child(list_el, "Initialization") if list_el is not None else None
    if init_el is None:
        init_el = _child(rep_el, "Initialization")
    if init_el is None:
        init_el = _child(adapt_el, "Initialization")
    if init_el is not None and init_el.get("sourceURL"):
        rep.initialization_url = resolve_url(base_url, init_el.get("sourceURL"))
        for seg in _children(list_el, "SegmentURL") if list_el is not None else []:
            if seg.get("media"): rep.segment_urls.append(resolve_url(base_url, seg.get("media")))
        return
    if template is not None:
        media_t = template.get("media"); init_t = template.get("initialization")
        if init_t: rep.initialization_url = resolve_url(base_url, _template_value(init_t, rep, 0))
        if not media_t: raise ExtractionError("SegmentTemplate has no media attribute")
        timescale = float(template.get("timescale") or 1)
        dur = template.get("duration")
        seg_dur = (float(dur)/timescale) if dur else None
        total = parse_duration(_attr(period_el, "duration") or mpd_el.get("mediaPresentationDuration"))
        start = int(template.get("startNumber") or 1)
        # SegmentTimeline support: count <S> entries when present.
        timeline = _child(template, "SegmentTimeline")
        count = None
        if timeline is not None:
            count = sum(int(s.get("r") or 0)+1 for s in _children(timeline, "S"))
        elif seg_dur and total:
            count = int(math.ceil(total/seg_dur))
        if not count: raise ExtractionError("could not determine DASH segment count (no timeline/duration)")
        for n in range(start, start+count):
            rep.segment_urls.append(resolve_url(base_url, _template_value(media_t, rep, n)))
        return
    if list_el is not None:
        for seg in _children(list_el, "SegmentURL"):
            if seg.get("media"): rep.segment_urls.append(resolve_url(base_url, seg.get("media")))
        return
    raise ExtractionError(f"representation {rep.id!r} has no segment information")

def parse_mpd(text: str, base_url: str) -> DashManifest:
    try: root = ET.fromstring(text or "")
    except ET.ParseError as exc: raise ExtractionError(f"invalid MPD XML: {exc}") from exc
    if _local(root.tag) != "MPD": raise ExtractionError("not a DASH MPD document")
    manifest = DashManifest(duration=parse_duration(root.get("mediaPresentationDuration")))
    if root.iter() is not None and any(_local(e.tag) == "ContentProtection" for e in root.iter()):
        manifest.encrypted = True
    for period in _children(root, "Period"):
        for adapt in _children(period, "AdaptationSet"):
            adapt_mime = adapt.get("mimeType")
            for rep_el in _children(adapt, "Representation"):
                rep = Representation(
                    id=rep_el.get("id") or "",
                    mime_type=rep_el.get("mimeType") or adapt_mime,
                    bandwidth=int(rep_el.get("bandwidth")) if (rep_el.get("bandwidth") or "").isdigit() else None,
                    width=int(rep_el.get("width")) if (rep_el.get("width") or "").isdigit() else None,
                    height=int(rep_el.get("height")) if (rep_el.get("height") or "").isdigit() else None,
                    codecs=rep_el.get("codecs") or adapt.get("codecs"),
                )
                _segment_urls(rep_el, adapt, period, root, base_url, rep)
                manifest.representations.append(rep)
    if not manifest.representations: raise ExtractionError("MPD has no representations")
    return manifest

def choose_representation(reps: list, choice: str = "best") -> Representation:
    videos = [r for r in reps if (r.mime_type or "").startswith("video/")] or list(reps)
    if choice in ("best", "worst"):
        key = lambda r: (r.bandwidth or 0, (r.width or 0)*(r.height or 0))
        return (max if choice == "best" else min)(videos, key=key)
    for r in videos:
        if r.id == choice: return r
    if choice.isdigit() and 1 <= int(choice) <= len(videos): return videos[int(choice)-1]
    raise ExtractionError(f"no DASH representation matching {choice!r}")

def ensure_supported(manifest: DashManifest) -> None:
    if manifest.encrypted:
        raise UnsupportedError("encrypted DASH (ContentProtection present) is not supported — VidDown does not decrypt streams")
