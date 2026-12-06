# VidDown — product context
<!-- Inferred from the project brief + README/docs (impeccable init, assumptions labelled). -->

## Product
VidDown is a dependency-free Python CLI that downloads publicly accessible
media (direct files, HLS, DASH, media embedded in public pages) — a
learnable, auditable alternative/complement to yt-dlp for generic web media.

## Users
The maintainer and learners/developers who want to download media they own
or may download, test geo/streaming features, and understand how modern
web video delivery works.

## Purpose (this surface: TUI)
Batch downloading without leaving the terminal: paste URLs into a queue
(Stacher-style layout), choose format + output, run all, watch per-item
and overall progress, resume/retry from a persisted queue.

## Principles
- Keyboard-first, familiar Operate patterns; the tool disappears into the task.
- Honest states: queued / fetching / downloading / done / failed are always legible.
- No DRM, paywall, or login-wall circumvention — errors say so plainly.
- Restrained colour: one accent for the primary action/selection; semantic
  status colours only. No gradients, glass, or decorative motion.
- Works offline against the queue; network only when downloading.

## Assumptions (inferred, confirm in review)
- "Stacher 7 UI" = its layout/interaction pattern adapted to a terminal
  (URL bar, quality selector, queue cards, status footer), original code/copy.
- Terminal target is Unix curses first; Windows shows a clear fallback message.
