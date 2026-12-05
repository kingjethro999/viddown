"""--match-filter expressions, e.g. 'duration < 60 & ext = mp4'."""
from __future__ import annotations
import re
from .errors import ValidationError

FIELDS = {"duration", "ext", "id", "kind", "height", "width", "tbr", "title", "vbr", "abr"}
_OP_RE = re.compile(r"^(\w+)\s*(==|!=|<=|>=|<|>|=)\s*(.+)$")

def parse_filter(spec: str) -> list[tuple[str, str, str]]:
    terms = []
    for part in str(spec).split("&"):
        part = part.strip()
        if not part: continue
        m = _OP_RE.match(part)
        if not m: raise ValidationError(f"invalid --match-filter term {part!r} (expected e.g. 'duration < 60')")
        field, op, value = m.group(1).lower(), m.group(2), m.group(3).strip().strip("'\"")
        if field not in FIELDS: raise ValidationError(f"unknown --match-filter field {field!r}; choose from {sorted(FIELDS)}")
        terms.append((field, op, value))
    if not terms: raise ValidationError("empty --match-filter")
    return terms

def _field_value(field: str, candidate, title: str | None):
    return {"duration": getattr(candidate, "duration", None), "ext": getattr(candidate, "ext", None),
            "id": getattr(candidate, "format_id", None), "kind": getattr(candidate, "kind", None),
            "height": getattr(candidate, "height", None), "width": getattr(candidate, "width", None),
            "tbr": getattr(candidate, "tbr", None), "title": title,
            "vbr": getattr(candidate, "tbr", None) if getattr(candidate, "kind", None) == "video" else None,
            "abr": getattr(candidate, "tbr", None) if getattr(candidate, "kind", None) == "audio" else None}[field]

def _compare(actual, op: str, wanted: str) -> bool:
    if actual is None:
        return op == "!=" and wanted.lower() != "none"
    try:
        a, w = float(actual), float(wanted)
    except (TypeError, ValueError):
        a, w = str(actual), wanted
    return {"==": a == w, "=": a == w, "!=": a != w, "<": a < w, "<=": a <= w, ">": a > w, ">=": a >= w}[op]

def candidate_matches(terms: list[tuple[str, str, str]], candidate, title: str | None = None) -> bool:
    return all(_compare(_field_value(f, candidate, title), op, v) for f, op, v in terms)

def filter_candidates(candidates: list, spec: str, title: str | None = None) -> list:
    terms = parse_filter(spec)
    return [c for c in candidates if candidate_matches(terms, c, title)]
