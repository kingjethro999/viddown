"""Config file: ~/.config/viddown/config.toml (flat keys), CLI overrides win."""
from __future__ import annotations
import os, sys
from dataclasses import dataclass
from pathlib import Path
from .errors import ConfigError

@dataclass
class Config:
    output_dir: str | None = None
    user_agent: str | None = None
    proxy: str | None = None
    cookies: str | None = None
    retries: int = 3
    timeout: float = 15.0
    quiet: bool = False

def config_dir() -> Path:
    home = os.environ.get("VIDDOWN_HOME")
    if home: return Path(home).expanduser()
    if sys.platform == "win32":
        base = os.environ.get("APPDATA"); return (Path(base) if base else Path.home())/"viddown"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return ((Path(xdg) if xdg else Path.home()/".config")/"viddown")

def default_config_path() -> Path: return config_dir()/"config.toml"

def _strip_comment(line: str) -> str:
    in_single = in_double = False
    for i, ch in enumerate(line):
        if ch == "'" and not in_double: in_single = not in_single
        elif ch == '"' and not in_single: in_double = not in_double
        elif ch == "#" and not in_single and not in_double: return line[:i]
    return line

def _mini_toml(text: str) -> dict:
    out = {}
    for raw in text.splitlines():
        line = _strip_comment(raw).strip()
        if not line or (line.startswith("[") and line.endswith("]")): continue
        if "=" not in line: raise ConfigError(f"invalid config line: {raw!r}")
        key, value = (part.strip() for part in line.split("=", 1))
        if not key or any(c.isspace() for c in key) or value.startswith("="):
            raise ConfigError(f"invalid config line: {raw!r}")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'": value = value[1:-1]
        elif value.lower() in ("true", "false"): value = value.lower() == "true"
        else:
            try: value = int(value)
            except ValueError:
                try: value = float(value)
                except ValueError: pass
        out[key] = value
    return out

def load_config(path=None) -> dict:
    p = Path(path) if path else default_config_path()
    if not p.is_file(): return {}
    try: text = p.read_text(encoding="utf-8")
    except OSError as exc: raise ConfigError(f"could not read config {p}: {exc}") from exc
    try:
        import tomllib
        data = tomllib.loads(text)
    except ModuleNotFoundError:
        data = _mini_toml(text)
    except Exception as exc:
        raise ConfigError(f"invalid TOML in {p}: {exc}") from exc
    flat = {}
    for k, v in data.items():
        if isinstance(v, dict): flat.update({kk: vv for kk, vv in v.items() if not isinstance(vv, (dict, list))})
        elif not isinstance(v, list): flat[k] = v
    return flat

def build_config(overrides: dict | None = None, path=None) -> Config:
    data = load_config(path)
    for k, v in (overrides or {}).items():
        if v is not None: data[k] = v
    fields = {f for f in Config.__dataclass_fields__}
    cleaned = {k: v for k, v in data.items() if k in fields}
    try: cfg = Config(**cleaned)
    except TypeError as exc: raise ConfigError(str(exc)) from exc
    if int(cfg.retries) < 0: raise ConfigError("config retries must be >= 0")
    if float(cfg.timeout) <= 0: raise ConfigError("config timeout must be > 0")
    cfg.retries = int(cfg.retries); cfg.timeout = float(cfg.timeout)
    return cfg
