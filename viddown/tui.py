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
        if key == "esc":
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
