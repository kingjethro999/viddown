# Usage guide

## Basics
```sh
viddown https://example.com/video.mp4
viddown -F https://example.com/page            # list formats first
viddown -f 2 https://example.com/page          # download format #2
viddown -f bestaudio https://example.com/page
viddown -j https://example.com/page            # JSON info, no download
```

## Format selection
`-f best` (largest video), `worst`, `bestaudio`/`worstaudio` (mp3/m4a
preferred), `all`, a numeric **index** from `-F`, or a **format id**
(e.g. `hls-2`, `dash-v3`). `--playlist-items 1,3-5` picks candidates by
position. `--match-filter 'height >= 720 & ext = mp4'` filters candidates
(fields: duration, ext, id, kind, height, width, tbr, vbr, abr, title).
`--max-downloads 3` stops after 3 files for a URL.

## Output
```sh
viddown -P ~/Videos -o '%(title)s.%(ext)s' URL
viddown -P ~/Videos -o 'series/' URL              # trailing slash = directory
viddown --restrict-filenames URL                  # ASCII-safe names
viddown --download-archive archive.txt URL        # skip finished URLs on re-runs
viddown --break-on-existing --download-archive archive.txt URL
```
Interrupted downloads keep a `.part` file; re-running resumes via HTTP
Range (disable with `--no-resume`).

## HLS & DASH specifics
```sh
viddown -F https://example.com/master.m3u8   # variants become formats hls-1..N
viddown -f hls-2 https://example.com/master.m3u8
viddown -F https://example.com/manifest.mpd  # dash-<representationId> formats
```
Segments download in parallel (`--threads`, default 4) and are written in
playlist order. Byte-range and fMP4-init-segment streams are supported.
Encrypted streams (EXT-X-KEY / ContentProtection) are refused clearly.

## Sites that need headers/cookies (your own access only)
```sh
viddown --user-agent firefox URL
viddown --referer 'https://example.com/start' URL
viddown --add-header 'X-Custom: value' URL
viddown --cookies ~/cookies.txt URL     # exported from YOUR browser
viddown --proxy http://127.0.0.1:7890 URL
viddown --retries 10 --timeout 30 URL
```
A 403 here means the site refused access; try the honest knobs above and
accept "no" if it persists. Never use leaked/shared cookies.

## Subtitles, thumbnails, audio
```sh
viddown --list-subs URL
viddown --write-subs --sub-langs en,fr URL
viddown --write-subs --convert-subs srt URL     # needs ffmpeg
viddown --write-thumbnail URL                   # og:image → <title>.jpg
viddown --extract-audio --audio-format opus --audio-quality 0 URL
viddown --embed-subs --write-subs URL           # mux subs into MP4 (ffmpeg)
```
(--extract-audio removes the source video unless `--keep-video`.)

## Batch & scripting
```sh
viddown --batch-file urls.txt                 # one URL/line, # comments
cat urls.txt | viddown --urls-from-stdin
viddown --print '%(title)s' -F URL            # template fields to stdout
viddown --exec 'echo done: {}' URL            # {} = downloaded file path
viddown --sleep-interval 2 URL1 URL2          # be gentle between downloads
viddown --rate-limit 2M URL                   # cap speed (bytes/sec)
viddown --max-filesize 500M --min-filesize 1M URL
viddown --match-title 'live|demo' URL1 URL2   # regex on title
viddown --doctor                              # python/ffmpeg/config check
```
Exit codes: 0 ok · 1 a URL failed (others may have succeeded) · 2 usage error.

## Troubleshooting
- **"no downloadable media found"** — the page likely builds its player
  with JavaScript, or needs login. Try `--cookies` (your export) or a
  different `--user-agent`; if it still fails, the media isn't statically
  accessible — that's a site limitation, not a crash (see
  `docs/limitations-and-ethics.md`).
- **403** — site refused the request. Honest knobs: `--user-agent`,
  `--referer`, your own `--cookies`, your own `--proxy`. Don't escalate.
- **Resume not working** — the server ignored Range (200 instead of 206):
  VidDown restarts cleanly and verifies size before finalising.
- **Stuck `.part` files** — delete them and retry; they're never renamed
  to finished files until the byte count checks out.
- **TLS errors on a test server** — `--no-check-certificate` exists for
  your own local testing only; never use it for real sites you care about.

## Batch downloads
```sh
viddown --batch-file urls.txt                      # sequential, one URL per line
viddown --batch-file urls.txt --batch-concurrent 4 # 4 URLs at once
viddown --batch-file urls.txt --batch-log batch.jsonl
viddown --save-queue queue.json URL1 URL2          # save now…
viddown --from-queue queue.json                    # …run later (statuses persist)
viddown --clear-queue                              # delete the saved queue entirely
viddown --batch-concurrent 3 --from-queue queue.json -P ~/Videos
```
Batch order is preserved in reports even when downloads run concurrently;
one failing URL never aborts the rest (exit code 1 if any failed).

## TUI (`--tui`)
Linux/macOS terminal queue UI (Stacher-style layout): URL bar with format
selector on top, output/concurrency toolbar, queue cards with
status/title/size/progress, footer with waiting/done counts + overall %.
Keys: type+Enter add **and download** (paste several URLs at once — downloads requested while one is running are queued automatically and start when it finishes) · Enter with an empty URL bar starts all queued items · Tab list · ↑↓/jk/wheel/PgUp/PgDn/Home/End scroll (arrows work from the URL bar too) · Enter download · D all ·
x remove · c clear completed · C clear ALL · f/F format · o output (Enter/Esc) · +/- concurrency · q quit.
State persists to `--queue-file` (default `~/.config/viddown/queue.json`);
seed it from the CLI: `viddown --tui URL1 URL2`.
