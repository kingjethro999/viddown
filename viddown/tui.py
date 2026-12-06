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
    pending_downloads: list = field(default_factory=list)  # indices requested while busy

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

    def queue_download(self, indices) -> list:
        """Record download intent for indices.

        Returns indices to start now (empty when a download is running —
        the intent is stored in pending_downloads and the adapter starts
        it when the current run finishes). Never silently drops requests.
        """
        wanted = [i for i in indices if 0 <= i < len(self.queue.items)]
        if self.running:
            for i in wanted:
                if i not in self.pending_downloads: self.pending_downloads.append(i)
            if wanted: self.message = f"Queued {len(wanted)} download(s) after the current one."
            return []
        return wanted

    def pop_pending(self) -> list:
        pending = [i for i in self.pending_downloads if 0 <= i < len(self.queue.items)]
        self.pending_downloads = []
        return pending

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

    def clear_all(self) -> int:
        n = len(self.queue.items)
        self.queue.items.clear(); self.selected = 0
        self.message = f"Cleared {n} item(s) from queue." if n else "Queue is already empty."
        return n

    def begin_output_edit(self) -> None:
        self.output_text = self.output_dir; self.focus = "output"

    def confirm_output(self) -> None:
        self.output_dir = self.output_text.strip() or "."; self.focus = "list"
        self.message = f"Output folder: {self.output_dir}"

def handle_key(state: TuiState, key: str) -> str:
    """Apply one normalised key. Returns an action for the curses adapter."""
    if key == "ctrl_c":
        return "quit"
    _NAV = {"down", "up", "wheel_down", "wheel_up", "page_down", "page_up", "home", "end"}
    if key in _NAV:
        state.focus = "list"
    elif state.focus in ("input", "output"):
        buf = "input_text" if state.focus == "input" else "output_text"
        if key == "enter":
            if state.focus == "input":
                if state.input_text.strip():
                    # Stacher pattern: Enter in the URL bar adds AND downloads.
                    return "download_selected" if state.add_from_input() else "add"
                if any(i.status in ("queued", "fetching", "failed") for i in state.queue.items):
                    return "download_all"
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
    if key in ("down", "wheel_down", "j"): state.selected += 1; state._clamp_selection(); return "redraw"
    if key in ("up", "wheel_up", "k"): state.selected -= 1; state._clamp_selection(); return "redraw"
    if key == "page_down": state.selected += 5; state._clamp_selection(); return "redraw"
    if key == "page_up": state.selected -= 5; state._clamp_selection(); return "redraw"
    if key == "home": state.selected = 0; return "redraw"
    if key == "end": state.selected = max(0, len(state.queue.items) - 1); return "redraw"
    if key == "enter": return "download_selected" if state.queue.items else "none"
    if key == "D": return "download_all" if state.queue.items else "none"
    if key in ("x", "d"): state.remove_selected(); return "remove"
    if key == "c": n = state.queue.clear_completed(); state.message = f"Cleared {n} completed."; state._clamp_selection(); return "clear"
    if key == "C": state.clear_all(); return "clear_all"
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
    placeholder = state.input_text if state.input_text else "Paste a URL and press Enter to download it..."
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
                 "Paste a URL in the bar above and press Enter — it queues and downloads.",
                 "Tab focuses the list: arrows move, Enter downloads selection, D downloads all.",
                 "f cycles format · o output folder · +/- concurrency · C clear all · q quit"]
        for i in range(avail):
            text = empty[i] if i < len(empty) else ""
            lines.append([Segment(_pad(("  " + text) if text else "", w), "header" if text == "No downloads yet." else "dim")])
    else:
        from .progress import format_bytes
        def _card_height(it) -> int:
            wrapped = _wrap2(it.title or it.url, w - 4)
            title_lines = 2 if wrapped[1].strip() else 1
            return 4 + title_lines  # borders + badge + title(s) + progress
        # visible window: accumulate whole cards from a scroll start that keeps selection visible
        heights = [_card_height(i) for i in items]
        def _window(start0: int) -> int:
            used = 0; n = 0
            idx = start0
            while idx < len(items):
                if n and used + heights[idx] > avail: break
                used += heights[idx]; n += 1; idx += 1
            return n
        start = 0
        while start < state.selected:
            n = _window(start)
            if start + n > state.selected: break
            start += 1
        fit = max(1, _window(start))
        for idx in range(start, min(len(items), start + fit)):
            item = items[idx]; selected = idx == state.selected
            border_style = "selected" if selected else "dim"
            badge, badge_style = status_label(item)
            size_text = format_bytes(item.bytes_total) if item.bytes_total else (item.format_id or "")
            lines.append([Segment(_pad("+" + "-" * (w - 2) + "+", w), border_style)])
            meta = f"{badge}   {size_text}".strip()
            lines.append([Segment("| " + _fit(meta, w - 4).ljust(w - 4) + " |", badge_style)])
            wrapped = _wrap2(item.title or item.url, w - 4)
            for tline in wrapped[: 2 if wrapped[1].strip() else 1]:
                lines.append([Segment("| " + _fit(tline, w - 4).ljust(w - 4) + " |", "selected" if selected else "plain")])
            pct = item.progress_percent
            prog = f"[{_bar(pct, 18)}] {pct if pct is not None else '--'}%  {format_bytes(item.bytes_done)}" + (f" / {format_bytes(item.bytes_total)}" if item.bytes_total else "")
            if item.status == "failed" and item.message: prog = item.message
            elif selected: prog += "   Enter download · x remove"
            lines.append([Segment("| " + _fit(prog, w - 4).ljust(w - 4) + " |", "error" if item.status == "failed" else ("accent" if item.status == "downloading" else "dim"))])
            lines.append([Segment(_pad("+" + "-" * (w - 2) + "+", w), border_style)])
    # 5. Footer status bar: waiting/done counts + overall progress
    while len(lines) < h - 2: lines.append([Segment(_pad("", w), "plain")])
    failed = counts.get("failed", 0)
    if w >= 56:
        counts_text = f" {waiting} waiting · {counts.get('done', 0)} done" + (f" · {failed} failed" if failed else "")
    elif w >= 44:
        counts_text = f" {waiting} waiting · {counts.get('done', 0)} done" + (f" · {failed} failed" if failed else "")
    else:
        counts_text = f" {waiting} waiting · {counts.get('done', 0)} done"
    overall = state.queue.overall_percent()
    overhead = len("[] 100% ")  # brackets + percent + spaces
    bar_w = max(3, min(max(8, w // 4), max(3, w - len(counts_text) - overhead)))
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
        lines.append([Segment(_pad(" Enter: add + download URL · Tab: queue list · Ctrl-C: quit", w), "dim")])
    else:
        lines.append([Segment(_pad(" ↑↓: move · Enter: download · D: all · x: remove · C: clear all · f: format · o: output · q: quit", w), "dim")])
    return lines[:h]

def curses_key_name(code: int) -> str:
    """Translate a curses getch() code to handle_key()'s normalised key."""
    if code is None or code < 0: return "none"
    named = {10: "enter", 13: "enter", 9: "tab", 27: "esc", 127: "backspace",
             263: "backspace", 259: "up", 258: "down", 260: "left", 261: "right", 3: "ctrl_c",
             338: "page_down", 339: "page_up", 262: "home", 360: "end"}
    if code in named: return named[code]
    try: ch = chr(code)
    except (ValueError, OverflowError): return "none"
    return ch if ch.isprintable() else "none"

def run_tui(state: TuiState, download_one=None, queue_file=None) -> None:
    """Curses adapter: renders render_frame(), polls keys, downloads in threads.

    download_one(item, progress_callback) -> int exit code (0 = success).
    Raises UnsupportedError where curses is unavailable (e.g. stock Windows).
    """
    try:
        import curses
    except ImportError as exc:
        from .errors import UnsupportedError
        raise UnsupportedError("the VidDown TUI needs curses (available on Linux/macOS; on Windows install `windows-curses` or use the CLI flags)") from exc
    import threading
    from .batch import run_batch
    from .errors import UnsupportedError  # noqa: F401  (re-exported for callers)
    from .models import DownloadResult

    def _save():
        if queue_file:
            try: state.queue.save(queue_file)
            except OSError as exc: state.message = f"Could not save queue: {exc}"

    def _start_download(indices, force=False):
        if download_one is None:
            state.message = "No downloader configured for this session."; return
        wanted = state.queue_download(indices)
        if state.running:
            return  # intent recorded in pending_downloads; main loop starts it later
        items = []
        for i in wanted:
            item = state.queue.items[i]
            if force or item.status not in ("done", "skipped"): items.append(item)
        if not items:
            state.message = "Nothing queued to download."; return
        state.running = True
        state.message = f"Downloading {len(items)} item(s)…"
        def worker():
            def proc(item):
                item.status = "fetching"
                def cb(done, total):
                    item.bytes_done = done; item.bytes_total = total; item.status = "downloading"
                try: code = download_one(item, cb)
                except Exception as exc: return DownloadResult(item.url, None, "error", item.bytes_done, str(exc), item.format_id)
                return DownloadResult(item.url, None, "downloaded" if code == 0 else "error",
                                      item.bytes_done, "" if code == 0 else "failed (see CLI output/errors)", item.format_id)
            try: run_batch(items, proc, workers=state.concurrent)
            finally:
                state.running = False; state.message = "Downloads finished."; _save()
        threading.Thread(target=worker, daemon=True).start()

    def main(stdscr):
        try: curses.curs_set(0)
        except curses.error: pass
        try: stdscr.keypad(True)  # decode arrows/Home/End/PgUp/PgDn as KEY_* codes
        except curses.error: pass
        try: curses.mousemask(curses.BUTTON1_PRESSED | curses.BUTTON4_PRESSED | curses.BUTTON5_PRESSED)
        except (curses.error, AttributeError): pass
        try:
            curses.start_color()
            curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
            curses.init_pair(2, curses.COLOR_YELLOW, curses.COLOR_BLACK)
            curses.init_pair(3, curses.COLOR_RED, curses.COLOR_BLACK)
            curses.init_pair(4, curses.COLOR_WHITE, curses.COLOR_BLACK)
            stdscr.bkgd(" ", curses.color_pair(4))  # dark surface everywhere
        except curses.error:
            pass
        def attr(style):
            base = {"accent": curses.A_BOLD, "dim": curses.A_DIM, "warn": curses.A_BOLD,
                    "error": curses.A_BOLD, "selected": curses.A_REVERSE | curses.A_BOLD,
                    "header": curses.A_BOLD}
            pair_n = {"accent": 1, "warn": 2, "error": 3, "header": 4, "selected": 1, "plain": 4}.get(style, 0)
            a = base.get(style, 0)
            if pair_n:
                try: a |= curses.color_pair(pair_n)
                except Exception: pass
            return a
        stdscr.timeout(100)
        while True:
            height, width = stdscr.getmaxyx()
            lines = render_frame(state, width, height)
            stdscr.erase()
            for y, segs in enumerate(lines):
                x = 0
                for seg in segs:
                    if x >= width: break
                    text = seg.text[: max(0, width - x)]
                    if text:
                        try: stdscr.addstr(y, x, text, attr(seg.style))
                        except curses.error: pass
                    x += len(text)
            stdscr.refresh()
            try: code = stdscr.getch()
            except KeyboardInterrupt: break
            if code < 0:
                if not state.running and state.pending_downloads:
                    _start_download(state.pop_pending())
                continue
            if code == 27:
                # Manual escape-sequence decode: some terminals/ncurses builds
                # deliver arrows as raw ESC [ B even with keypad(True).
                seq = ""
                stdscr.timeout(10)
                for _ in range(8):
                    c2 = stdscr.getch()
                    if c2 < 0 or c2 > 255: break
                    seq += chr(c2)
                    if seq in ("[A", "[B", "[C", "[D", "[H", "[F", "[5~", "[6~"): break
                    if len(seq) > 1 and seq[0] == "[" and (seq[-1].isalpha() or seq[-1] == "~"): break
                stdscr.timeout(100)
                key_name = {"[A": "up", "[B": "down", "[C": "right", "[D": "left",
                            "[H": "home", "[F": "end", "[5~": "page_up", "[6~": "page_down"}.get(seq, "esc")
            elif code == getattr(curses, "KEY_MOUSE", -999):
                try: _mid, _mx, _my, _mz, bstate = curses.getmouse()
                except curses.error: continue
                if bstate & getattr(curses, "BUTTON5_PRESSED", 0): key_name = "wheel_down"
                elif bstate & getattr(curses, "BUTTON4_PRESSED", 0): key_name = "wheel_up"
                else: continue
            else:
                key_name = curses_key_name(code)
            action = handle_key(state, key_name)
            if action == "quit": break
            if action == "download_selected": _save(); _start_download([state.selected], force=True)
            elif action == "download_all": _save(); _start_download(list(range(len(state.queue.items))))
            elif action in ("add", "remove", "clear", "clear_all", "output"): _save()
        _save()
    curses.wrapper(main)
