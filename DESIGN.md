# VidDown design system (terminal surface)

Derived from the built TUI (`viddown/tui.py`) — this file documents the
shipped system; it does not precede it speculatively. No raster assets
ship with VidDown, so there is no image provenance to record.

## Colour (restrained, one accent)
| Token | Curses pair / SGR | Used for |
|---|---|---|
| accent | pair 1 green (32), bold | Primary action `[Download]`, progress bars, COMPLETE/done states, footer percentage |
| warn | pair 2 yellow (33), bold | FETCHING METADATA… state |
| error | pair 3 red (31), bold | FAILED badge + error line |
| header | pair 4 white (37), bold | VIDDOWN title, empty-state heading |
| dim | A_DIM (2) | Queued/placeholder/toolbar/footer chrome |
| selected | A_REVERSE (7) + bold | Selected card borders |

Background stays the terminal default (39/49) — no painted fills, no
gradients (impossible and unwanted in curses), no glass.

## Layout (Operate mode, keyboard-first)
1. Header: wordmark left, queue counts right.
2. URL bar: bordered full-width input; format selector + `[Download]`
   pinned at its right edge (the primary action, Stacher-pattern layout).
3. Toolbar: output folder · concurrency · focus indicator.
4. Queue cards: status badge line, 2-line wrapped title, progress/error
   line, bordered; selected card reversed. List scrolls to keep selection visible.
5. Footer: `N waiting · N done (· N failed)` left, overall progress right;
   help/message line beneath.

## Type & motion
Terminal monospace only; hierarchy by weight/colour/case, never size.
No animation beyond progress updates (state conveyed, nothing decorative).
Focus is always visible (URL bar focus, reversed selected card, footer focus label).

## States
Empty (teaches the keys), queued, fetching, downloading %, complete,
skipped, failed (plain-language message) — all reachable and covered by
`tests/test_tui.py` plus PTY captures at 80×36 and 40×14.
