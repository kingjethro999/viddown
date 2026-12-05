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
