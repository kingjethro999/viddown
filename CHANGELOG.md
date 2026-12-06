# Changelog

Version bumps by `0.0.1` on every commit (see `CLAUDE.md`):
`0.0.9 -> 0.1.0`, `0.99.9 -> 1.0.0`. `git log --oneline` is the full history.

## [Unreleased]
### Added
- Every-commit versioning hook, starting at v0.0.1.
- Project scaffolding: MIT licence, docs, agent instructions.
- Direct/HLS/DASH downloading with resume, retries, rate/size limits; HTML media extraction (meta/video/audio/tracks/links/scripts).
- Format selection (best/worst/bestaudio/all/index/id), --playlist-items, --match-filter, title regexes, --max-downloads, --break-on-existing.
- Subtitles/thumbnails, ffmpeg audio extraction + subtitle convert/embed, --exec hooks, --print templates, shell completions, --doctor.
### Fixed
- Referer precedence (explicit --referer/--add-header now win over suggested headers), MPD SegmentList Initialization lookup, fallback TOML key/comment parsing.
- Batch downloads: `--batch-concurrent`, `--batch-log` (JSONL), `--save-queue`/`--from-queue` persisted queues.
- Terminal UI (`--tui`, curses): Stacher-style URL bar + queue cards + status footer, live progress, queue persistence (`--queue-file`).
- Installers: `install.sh` (Linux/macOS) and `install.ps1` (Windows) — venv + PATH-link, with uninstall/purge.
