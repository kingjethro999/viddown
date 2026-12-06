# VidDown

**Download publicly accessible videos/audio straight from a URL** — direct
media files, HLS (`.m3u8`) and DASH (`.mpd`) streams, and media embedded in
public web pages. A yt-dlp-style CLI in pure Python (standard library only).

```sh
viddown "https://example.com/video.mp4"
viddown -F "https://example.com/watch-page"     # list formats found
viddown -f bestaudio --extract-audio "https://example.com/watch-page"
viddown --batch-file urls.txt -P ~/Downloads
```

> **Scope & legality (please read):** VidDown downloads only **publicly
> accessible** media — content you own, have permission to download,
> public-domain/CC works, or anything the site's terms allow. It does
> **not** bypass DRM, paywalls, or login walls, and refuses encrypted
> streams with a clear error. `--cookies` uses a `cookies.txt` *you*
> exported from your own browser for your own accounts. Some sites will
> still return 403/login errors — that's the site refusing, and no honest
> tool should circumvent it. See `docs/limitations-and-ethics.md`.

## Install

```sh
git clone https://github.com/kingjethro999/viddown.git
cd viddown
./scripts/install-hooks.sh     # optional unless you commit (version hook)
pip install -e .               # optional: provides the `viddown` command
./install.sh                   # …or the one-shot installer (Linux/macOS):
                               # venv + ~/.local/bin link, --uninstall to undo
.\install.ps1                  # Windows PowerShell equivalent (venv + PATH shim)
python3 -m viddown --help      # …or run from the checkout, no install needed
./viddown.sh --help            # …or the no-install wrapper
```

Requires Python 3.10+. Optional: FFmpeg (only for `--extract-audio`).

## Quickstart

```sh
viddown -F https://example.com/page        # what formats are available?
viddown https://example.com/page           # best video format
viddown -f 2 https://example.com/page      # format #2 from the list
viddown -f bestaudio https://example.com/page
viddown --all https://example.com/page     # every format (careful: big)
viddown -o '%(title)s.%(ext)s' -P ~/Videos https://example.com/page
viddown --write-subs --write-info-json https://example.com/page
```

## What it handles

| Input | How |
|---|---|
| Direct file URL (`.mp4/.webm/.mp3/…`) | Streamed download with resume (`.part` + Range), retries |
| HLS master/media playlist (`.m3u8`) | Variant pick (`best/worst/<id>`), threaded segment download, byte-ranges, fMP4 init segments |
| DASH manifest (`.mpd`) | Representation pick, SegmentTemplate + SegmentList, init segment |
| HTML page | `og:video`/Twitter meta, `<video>/<audio>/<source>/<track>`, media links, bare media URLs in scripts |
| Encrypted HLS/DASH, login/paywall pages | Clear error — never circumvented |

## Useful flags

` -F/--list-formats` · `-j/--dump-json` · `-s/--simulate` · `-f/--format` ·
`-o/--output` (template) · `-P/--output-dir` · `--force` · `--no-resume` ·
`--batch-file` · `--urls-from-stdin` · `--download-archive FILE` ·
`--write-info-json` · `--write-subs` ·
`--extract-audio [--audio-format mp3] [--keep-video]` ·
`--match-title/--reject-title` · `--max-filesize/--min-filesize` ·
`--user-agent/--referer/--add-header/--cookies/--proxy/--timeout/--retries` ·
`--config/--ignore-config` · `--sleep-interval` · `--threads`

Full table: `viddown --help`, examples: `docs/usage.md`.
Config file: `~/.config/viddown/config.toml` (`VIDDOWN_HOME` overrides dir).

## Batch downloads & TUI

```sh
viddown --batch-file urls.txt -P ~/Videos
viddown --batch-file urls.txt --batch-concurrent 4 --batch-log results.jsonl
viddown --save-queue queue.json URL1 URL2      # bookmark a batch…
viddown --from-queue queue.json                # …download it later
viddown --tui                                  # terminal queue UI (below)
```

**TUI** (`viddown --tui`, Linux/macOS curses): a Stacher-style queue screen —
paste URLs into the top bar (Enter adds and downloads), Tab to the list, ↑↓ to select,
Enter downloads the selection, `D` downloads all queued, Enter on an empty URL bar also starts everything queued, and download requests made while one is running are queued automatically instead of being dropped, `x` removes, `C` clears the whole queue, `f` cycles
format (best/bestaudio/worst/all), `o` output folder, `+/-` concurrency.
Cards show status (QUEUED / FETCHING / DOWNLOADING % / COMPLETE / FAILED),
title, size and a progress bar; the footer summarises waiting/done counts
and overall progress. The queue persists to `--queue-file`
(default: config dir `queue.json`). On Windows without curses it prints a
clear fallback to the CLI flags.

## Development

```sh
python3 -m unittest discover -s tests -v    # integration tests use a localhost stub server
./scripts/install-hooks.sh                   # every commit auto-bumps VERSION by 0.0.1
```

Versioning/commit policy: `CLAUDE.md`. Architecture: `docs/architecture.md`.
Limits & ethics: `docs/limitations-and-ethics.md`. API (info JSON, config):
`docs/api.md`. MIT licensed (`LICENSE`). Security: `SECURITY.md`.
Contributing: `CONTRIBUTING.md`.

## Why not just yt-dlp?

yt-dlp is excellent and supports far more *sites* (it has per-site
extractors). VidDown intentionally covers the generic web — direct,
HLS, DASH and embedded media on public pages — in ~one dependency-free
package you can read, hack, and learn from. If a site needs a bespoke
extractor/JS challenge/login, VidDown will tell you plainly instead of
pretending. Use the right tool for the site; respect its terms.

## FAQ

**Why did VidDown refuse a site yt-dlp can handle?**
Most likely it needs a bespoke extractor, JavaScript execution, or login —
or it is DRM/paywalled (refused by design). Try the honest knobs in
`docs/usage.md` (your UA/referer/cookies), check the site's terms for your
use case, and use yt-dlp for sites needing its extractors.

**Is this legal?**
Downloading content you own / public-domain / CC / permitted by the site
and law: yes. Downloading others' copyrighted work to redistribute or
monetise: no. DRM/paywall circumvention: never (and refused in code).
See `docs/limitations-and-ethics.md`.

**Where does my data live?**
Config in `~/.config/viddown/`, downloads wherever `-P` says (default:
current directory). The download archive is wherever you point it.

## Troubleshooting
- **"no downloadable media found"** — JS player or login-gated page; try
  `--cookies` (your own export) / `--user-agent`, accept refusal if it persists.
- **403 errors** — the site refused the request; the error message lists
  the legitimate options. VidDown won't bypass it.
- **Resume seems ignored** — the server replied 200 to Range; VidDown
  restarts cleanly and only finalises `.part` files at the verified size.
- **Run `viddown --doctor`** for Python/FFmpeg/config diagnostics.
