"""VidDown TUI state + key handling (curses adapter lives below the model).

Layout follows the classic desktop-download-queue pattern (Stacher-style):
a wide URL bar with a format selector and download action, a toolbar row,
queue "cards" (status, title, size, progress, actions), and a status
footer with waiting/done counts and overall progress. Original code/copy;
keyboard-first, restrained colour, no gradients or decorative motion.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from .batch import BatchQueue
from .errors import ValidationError

FORMATS = ["best", "bestaudio", "worst", "all"]

@dataclass
class TuiState:
    queue: BatchQueue = field(default_factory=BatchQueue)
    selected: int = 0
    focus: str = "input"          # input | list | output
    input_text: str = ""
    output_text: str = ""
    format_choice: str = "best"
    output_dir: str = "."
    concurrent: int = 1
    message: str = ""
    running: bool = False

    def __post_init__(self):
        if self.format_choice not in FORMATS: self.format_choice = "best"
        self.concurrent = max(1, min(8, int(self.concurrent or 1)))
        self._clamp_selection()

    def _clamp_selection(self) -> None:
        if not self.queue.items: self.selected = 0
        else: self.selected = max(0, min(self.selected, len(self.queue.items) - 1))

    @property
    def selected_item(self):
        self._clamp_selection()
        return self.queue.items[self.selected] if self.queue.items else None

    def add_from_input(self) -> bool:
        text = self.input_text.strip()
        if not text: self.message = "Type or paste a URL first."; return False
        try:
            item, is_new = self.queue.add(text)
        except ValidationError as exc:
            self.message = f"Invalid URL: {exc}"; return False
        self.input_text = ""
        self.selected = self.queue.items.index(item)
        self.message = f"Added to queue: {item.url}" if is_new else f"Already in queue: {item.url}"
        return is_new

    def cycle_format(self, step: int = 1) -> str:
        i = FORMATS.index(self.format_choice)
        self.format_choice = FORMATS[(i + step) % len(FORMATS)]
        self.message = f"Format: {self.format_choice}"
        return self.format_choice

    def adjust_concurrent(self, delta: int) -> int:
        self.concurrent = max(1, min(8, self.concurrent + delta))
        self.message = f"Concurrent downloads: {self.concurrent}"
        return self.concurrent

    def remove_selected(self) -> bool:
        if not self.queue.items: self.message = "Queue is empty."; return False
        item = self.queue.remove_at(self.selected); self._clamp_selection()
        self.message = f"Removed: {item.url}"; return True

    def move_selected(self, delta: int) -> None:
        if not self.queue.items: return
        new_index = max(0, min(len(self.queue.items) - 1, self.selected + delta))
        if new_index != self.selected:
            self.queue.move(self.selected, new_index); self.selected = new_index

    def begin_output_edit(self) -> None:
        self.output_text = self.output_dir; self.focus = "output"

    def confirm_output(self) -> None:
        self.output_dir = self.output_text.strip() or "."; self.focus = "list"
        self.message = f"Output folder: {self.output_dir}"

def handle_key(state: TuiState, key: str) -> str:
    """Apply one normalised key. Returns an action for the curses adapter."""
    if key == "ctrl_c":
        return "quit"
    if state.focus in ("input", "output"):
        buf = "input_text" if state.focus == "input" else "output_text"
        if key == "enter":
            if state.focus == "input":
                state.add_from_input(); return "add"
            state.confirm_output(); return "output"
        if key == "esc" or key == "tab":
            state.focus = "list"; return "focus"
        if key == "backspace":
            setattr(state, buf, getattr(state, buf)[:-1]); return "redraw"
        if len(key) == 1 and key.isprintable():
            setattr(state, buf, getattr(state, buf) + key); return "redraw"
        return "none"
    # list focus
    if key == "q": return "quit"
    if key in ("tab", "a"): state.focus = "input"; return "focus"
    if key in ("down", "j"): state.selected += 1; state._clamp_selection(); return "redraw"
    if key in ("up", "k"): state.selected -= 1; state._clamp_selection(); return "redraw"
    if key == "enter": return "download_selected" if state.queue.items else "none"
    if key == "D": return "download_all" if state.queue.items else "none"
    if key in ("x", "d"): state.remove_selected(); return "remove"
    if key == "c": n = state.queue.clear_completed(); state.message = f"Cleared {n} completed."; state._clamp_selection(); return "clear"
    if key == "f": state.cycle_format(1); return "format"
    if key == "F": state.cycle_format(-1); return "format"
    if key == "+": state.adjust_concurrent(1); return "concurrent"
    if key == "-": state.adjust_concurrent(-1); return "concurrent"
    if key == "o": state.begin_output_edit(); return "focus"
    return "none"

@dataclass(frozen=True)
class Segment:
    text: str
    style: str = "plain"  # plain|accent|dim|warn|error|selected|header

def plain_line(segments) -> str:
    return "".join(s.text for s in segments)

def status_label(item) -> tuple[str, str]:
    """(badge text, style) for a queue item."""
    if item.status == "done": return "COMPLETE", "accent"
    if item.status == "failed": return "FAILED", "error"
    if item.status == "skipped": return "SKIPPED", "dim"
    if item.status == "fetching": return "FETCHING METADATA...", "warn"
    if item.status == "downloading":
        pct = item.progress_percent
        return (f"DOWNLOADING {pct}%" if pct is not None else "DOWNLOADING"), "accent"
    return "QUEUED", "dim"

def _fit(text: str, width: int) -> str:
    text = str(text).replace("\n", " ").replace("\r", " ")
    if len(text) <= width: return text
    return text[: max(0, width - 1)] + ("…" if width > 0 else "")

def _pad(text: str, width: int) -> str:
    return _fit(text, width).ljust(width)

def _bar(pct: int | None, width: int) -> str:
    if width <= 0: return ""
    pct = 0 if pct is None else max(0, min(100, pct))
    filled = round(width * pct / 100)
    return "#" * filled + "-" * (width - filled)

def _wrap2(text: str, width: int) -> list[str]:
    import textwrap
    words = textwrap.wrap(str(text), width=max(1, width), break_long_words=True, break_on_hyphens=False) or [""]
    if len(words) <= 2: return words + [""] * (2 - len(words))
    return [words[0], _fit(" ".join(words[1:]), width)]

def render_frame(state: TuiState, width: int, height: int) -> list[list[Segment]]:
    w = max(20, int(width)); h = max(8, int(height))
    counts = state.queue.counts()
    waiting = counts.get("queued", 0) + counts.get("fetching", 0) + counts.get("downloading", 0)
    lines: list[list[Segment]] = []
    # 1. Header (menu-style, like the desktop app's top bar)
    right = f"{len(state.queue.items)} in queue · {counts.get('done', 0)} done "
    left = " VIDDOWN "
    lines.append([Segment(left, "header"), Segment(_pad("", w - len(left) - len(right)), "plain"), Segment(right, "dim")])
    # 2. URL bar (bordered, format selector + download action at right edge)
    lines.append([Segment("+" + "-" * (w - 2) + "+", "dim")])
    suffix = f"[{state.format_choice}] [Download] "
    placeholder = state.input_text if state.input_text else "Paste a URL and press Enter to add it..."
    mid_len = max(0, w - 2 - len(suffix))
    style = "plain" if state.input_text else "dim"
    lines.append([Segment("|", "dim"), Segment(_fit(" " + placeholder, mid_len).ljust(mid_len), style),
                  Segment(suffix, "accent"), Segment("|", "dim")])
    lines.append([Segment("+" + "-" * (w - 2) + "+", "dim")])
    # 3. Toolbar row
    focus_label = {"input": "URL bar", "list": "Queue list", "output": "Output folder"}[state.focus]
    toolbar = f" Output: {_fit(state.output_dir, 28)}   Concurrent: {state.concurrent}   Focus: {focus_label}"
    lines.append([Segment(_pad(toolbar, w), "dim")])
    # 4. Queue cards (or empty state)
    footer_h = 2
    avail = max(0, h - len(lines) - footer_h)
    items = state.queue.items
    if not items:
        empty = ["", "No downloads yet.", "",
                 "Paste a URL in the bar above and press Enter to add it to the queue.",
                 "Then press Tab, select with arrows, Enter to download (D = all).",
                 "f cycles format · o output folder · +/- concurrency · q quit"]
        for i in range(avail):
            text = empty[i] if i < len(empty) else ""
            lines.append([Segment(_pad(("  " + text) if text else "", w), "header" if text == "No downloads yet." else "dim")])
    else:
        from .progress import format_bytes
        card_h = 6
        fit = max(1, avail // card_h)
        start = 0
        if state.selected >= fit: start = state.selected - fit + 1
        start = max(0, min(start, max(0, len(items) - fit)))
        for idx in range(start, min(len(items), start + fit)):
            item = items[idx]; selected = idx == state.selected
            border_style = "selected" if selected else "dim"
            badge, badge_style = status_label(item)
            size_text = format_bytes(item.bytes_total) if item.bytes_total else (item.format_id or "")
            lines.append([Segment(_pad("+" + "-" * (w - 2) + "+", w), border_style)])
            meta = f"{badge}   {size_text}".strip()
            lines.append([Segment("| " + _fit(meta, w - 4).ljust(w - 4) + " |", badge_style)])
            for tline in _wrap2(item.title or item.url, w - 4):
                lines.append([Segment("| " + _fit(tline, w - 4).ljust(w - 4) + " |", "selected" if selected else "plain")])
            pct = item.progress_percent
            prog = f"[{_bar(pct, 18)}] {pct if pct is not None else '--'}%  {format_bytes(item.bytes_done)}" + (f" / {format_bytes(item.bytes_total)}" if item.bytes_total else "")
            if item.status == "failed" and item.message: prog = item.message
            elif selected: prog += "   Enter download · x remove"
            lines.append([Segment("| " + _fit(prog, w - 4).ljust(w - 4) + " |", "error" if item.status == "failed" else ("accent" if item.status == "downloading" else "dim"))])
            lines.append([Segment(_pad("+" + "-" * (w - 2) + "+", w), border_style)])
    # 5. Footer status bar: waiting/done counts + overall progress
    while len(lines) < h - 2: lines.append([Segment(_pad("", w), "plain")])
    counts_text = f" {waiting} waiting · {counts.get('done', 0)} done" + (f" · {counts.get('failed', 0)} failed" if counts.get("failed") else "")
    overall = state.queue.overall_percent()
    bar_w = max(8, w // 4)
    right_text = f"[{_bar(overall, bar_w)}] {overall}% "
    mid = max(0, w - len(counts_text) - len(right_text))
    lines.append([Segment(counts_text + " " * mid, "dim"), Segment(right_text, "accent")])
    # 6. Help / message line
    if state.focus == "output":
        help_text = f" Output folder: {state.output_text}  (Enter confirm · Esc cancel)"
        lines.append([Segment(_pad(help_text, w), "accent")])
    elif state.message:
        lines.append([Segment(_pad(" " + state.message, w), "accent")])
    elif state.focus == "input":
        lines.append([Segment(_pad(" Enter: add URL · Tab: queue list · Ctrl-C: quit", w), "dim")])
    else:
        lines.append([Segment(_pad(" ↑↓: move · Enter: download · D: all · x: remove · f: format · o: output · q: quit", w), "dim")])
    return lines[:h]
