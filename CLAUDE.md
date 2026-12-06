# VidDown — agent instructions (Claude / OpenCode: read this first)

VidDown is a yt-dlp-style CLI that downloads **publicly accessible** media:
direct files, HLS (.m3u8) and DASH (.mpd) streams, and media embedded in
public HTML pages. Read `README.md` + `docs/` before changing behaviour.

## Legal/safety scope (non-negotiable)
- Only content the user owns, has permission for, is public-domain/CC, or
  whose site terms allow downloading. State this in docs/UI when relevant.
- NO DRM circumvention, NO paywall/login bypass, NO credential theft.
  `--cookies` accepts only a cookies.txt the user exported from **their own**
  browser/account. A 403/login wall gets a clear error, not a bypass attempt.
- Encrypted HLS/DASH (EXT-X-KEY/SAMPLE-AES/Widevine) = clear unsupported
  error, never decryption attempts.
- Validate every URL (http/https only), never follow file://, localhost
  metadata endpoints etc. through user-supplied redirect tricks blindly —
  downloads write only under the chosen output dir/template.

## Versioning — EVERY commit bumps by 0.0.1 (non-negotiable)
- `VERSION` is the source of truth, starting at `0.0.1` for the first commit.
- Pre-commit hook (`.githooks/pre-commit` -> `scripts/bump_version.py`; enable
  via `scripts/install-hooks.sh`) auto-bumps on **every** commit and re-stages
  `VERSION`, `viddown/__init__.py`, `pyproject.toml` so they agree.
- Rule: patch+1; `x.x.9 -> x.(x+1).0`; `x.99.9 -> (x+1).0.0`. 10 commits from
  0.0.0 == v0.1.0. Verify: `cat VERSION`, `git log --oneline | wc -l`.
- NEVER `--no-verify`, never amend/rebase published history, never hand-edit
  version files. Missing hook? run `python3 scripts/bump_version.py`.

## Commits — one logical change per commit
- EVERY feature/fix/logic/edit separately (`feat/fix/test/docs/chore/ci/
  refactor(scope): summary`). 12 feats with ~50 fixes/edits => 150+ commits.
- Purpose: readable, `git revert <sha>`-able history. No squashing/batching.
- Run relevant tests BEFORE committing: `python3 -m unittest discover -s tests -v`,
  `python3 -m compileall -q viddown scripts tests`,
  `python3 scripts/bump_version.py --check`.

## Architecture map
- `cli.py` yt-dlp-style flags · `client.py` HTTP (headers/cookies/proxy/range)
  · `extract.py` HTML/meta/media discovery · `m3u8.py` HLS parsing ·
  `mpd.py` DASH parsing · `downloader.py` direct/HLS/DASH downloads+resume ·
  `models.py` candidate/result dataclasses · `naming.py` output templates ·
  `archive.py` download-archive · `config.py` config file ·
  `progress.py` stderr progress · `ffmpeg.py` optional audio extraction ·
  `info.py` `--dump-json` payloads · `headers.py` UA presets + cookies.txt ·
  `doctor.py` diagnostics · `completion.py` completions · `batch.py` batch
  queue + concurrent runner · `tui.py` curses queue UI (`--tui`) ·
  `install.sh`/`install.ps1` one-shot installers (venv + PATH link).

## Quality rules
- Python stdlib only (tonllib for config on 3.11+ with fallback parser).
- Integration tests must use a localhost stub server, never the real internet.
- Keep errors clean (exit 1/2 with message, no tracebacks for user errors).
- Update README/docs/CHANGELOG with user-visible changes.
