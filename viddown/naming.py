"""Output filename templates, sanitisation, and path confinement."""
from __future__ import annotations
import re
from pathlib import Path
from .errors import ValidationError
from .urlutil import ext_from_content_type, url_extension

_TEMPLATE_RE = re.compile(r"%\((\w+)\)(\d*)([sd])")

def sanitize_filename(name: str, restrict: bool = False, max_len: int = 180) -> str:
    s = str(name or "")
    s = s.replace("/", "_").replace("\\", "_").replace("\x00", "_")
    s = "".join(c if ord(c) >= 32 else "_" for c in s)
    if restrict: s = "".join(c if ord(c) < 128 and c not in '<>:"|?*' else "_" for c in s)
    else: s = "".join(c if c not in '<>:"|?*' else "_" for c in s)
    s = re.sub(r"\s+", " ", s).strip().strip(". ")
    if not s: s = "download"
    return s[:max_len].strip(". ") or "download"

def expand_template(template: str, info: dict, restrict: bool = False, sanitize: bool = True) -> str:
    def repl(m):
        field, width, conv = m.group(1), m.group(2), m.group(3)
        value = info.get(field, "")
        if value is None: value = ""
        if conv == "d":
            try: num = int(value)
            except (TypeError, ValueError): raise ValidationError(f"template field {field!r} must be an integer, got {value!r}") from None
            return f"{num:0{width}d}" if width else str(num)
        text = str(value)
        return f"{text:>{width}s}" if width else text
    out = _TEMPLATE_RE.sub(repl, template)
    if not sanitize: return out
    # Sanitise each path segment so templates cannot escape the output dir.
    parts = [sanitize_filename(seg, restrict=restrict) if seg not in ("..",) else "_" for seg in out.replace("\\", "/").split("/")]
    return "/".join(parts)

def candidate_ext(candidate, content_type: str = "") -> str:
    if getattr(candidate, "ext", None): return candidate.ext.lower().lstrip(".")
    ext = url_extension(getattr(candidate, "url", "")).lstrip(".")
    if ext: return ext
    return ext_from_content_type(content_type) or "bin"

def default_filename(title: str, candidate, index: int = 1, content_type: str = "", restrict: bool = False) -> str:
    base = sanitize_filename(title or "download", restrict=restrict)
    ext = candidate_ext(candidate, content_type)
    prefix = f"{index:02d} - " if index and index > 1 else ""
    return f"{prefix}{base}.{ext}" if ext else base

def ensure_within_dir(path, output_dir) -> Path:
    out = Path(output_dir).resolve(); target = (out / Path(path)).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    if out != target and out not in target.parents:
        raise ValidationError(f"output path escapes output directory: {path!r}")
    return target

def unique_path(path, overwrite: bool = False) -> Path:
    p = Path(path)
    if overwrite or not p.exists(): return p
    stem, suffix, i = p.stem, p.suffix, 1
    while True:
        cand = p.with_name(f"{stem} ({i}){suffix}")
        if not cand.exists(): return cand
        i += 1
