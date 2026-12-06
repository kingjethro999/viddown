---
version: 1
slug: "viddown-tui-py"
primary_target: "viddown/tui.py"
related_targets: []
---

Scope: VidDown terminal UI (viddown/tui.py), Operate mode. Audience: owner downloading batches of public/owned media. Job: paste URLs, choose format/output, run queue, monitor progress. Constraints: keyboard-first curses, stdlib only, no network except downloads, no circumvention features.

## Direction contract
THESIS: A Stacher-pattern download queue in the terminal — paste, queue, download — refusing the generic log-scroll CLI dump in favour of visible per-item state.
OWN-WORLD: Dark terminal surface, one green accent for primary action/selection/progress, amber fetching, red failed, dim queued; bordered URL bar and queue cards; tabular counts in the footer.
STORY: The user pastes a URL, sees it become a card, presses download, and trusts the footer counts and per-card progress until every card reads Complete or shows a plain-language error.
FIRST VIEWPORT: Title bar, full-width bordered URL input with Format selector and Download action at its right edge, toolbar row (output + concurrency), then queue cards filling the middle, status footer pinned at the bottom. Primary action sits in the URL bar and on Enter in the list.
FORM: Pinned direction, no roll: seed: none (pinned) — "do like stacher 7 ui"
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
