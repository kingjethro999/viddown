# Architecture

```
URL ─▶ info.resolve_url_media ─▶ MediaInfo(candidates)
                                   │  ├─ direct file → downloader._download_direct (Range/.part resume)
                                   │  ├─ HLS playlist → m3u8.parse → threaded segment fetch → concat
                                   │  ├─ DASH manifest → mpd.parse → init+segments fetch → concat
                                   │  └─ HTML page → extract (og:/video/audio/track/links/regex)
                                   ▼
                         naming (templates, sanitise, confine) → output dir
Optional after download: ffmpeg audio extract / subtitle convert+embed, --exec
```

| Piece | Files | Responsibility |
|---|---|---|
| CLI | `cli.py` | yt-dlp-style flags, config merge, per-URL loop, exit codes (0 ok / 1 per-URL failure / 2 usage) |
| HTTP | `client.py`, `headers.py` | UA presets, custom headers, user's cookies.txt, proxy, retries/backoff, Range, opt-in insecure TLS |
| Resolve | `info.py` | Classify URL (direct/HLS/DASH/page), expand playlists to format candidates |
| Extract | `extract.py` | og:/twitter meta, media elements, tracks, links, bare URLs; priority + dedupe + format ids |
| HLS | `m3u8.py` | Master variants, media segments, byte-ranges, init segment, encryption refusal |
| DASH | `mpd.py` | Representations, SegmentTemplate/Timeline/List, `$Number%05d$` templates, encryption refusal |
| Download | `downloader.py` | Selection (best/worst/bestaudio/all/index/id), resume, size/rate limits, archive skips |
| Output | `naming.py`, `archive.py` | `%(title)s`-style templates, traversal confinement, uniquifier, download-archive |
| Misc | `config.py`, `progress.py`, `filters.py`, `ffmpeg.py`, `doctor.py`, `completion.py` | Config file, progress bar, match-filters, audio/subtitle ffmpeg, diagnostics, generated completions |
| Batch | `batch.py` | Queue model (persisted JSON), batch-text parsing, concurrent runner with per-item error capture |
| TUI | `tui.py` | Pure state/keyboard model + Stacher-style renderer; curses adapter downloads in threads with live progress |

## Design choices
- **Python stdlib only** (urllib, html.parser, xml.etree, tomllib): zero
  install friction, fully auditable — the opposite of a 2000-extractor blob.
- **No per-site extractors.** Generic web only: direct/HLS/DASH/embedded.
  Sites needing JS players, challenges, or logins produce a clear error
  with the legitimate knobs to try (--user-agent/--referer/--cookies).
- **Resume via `.part` + HTTP Range**, verified against Content-Range;
  incomplete files never masquerade as finished ones.
- **Segment downloads preserve order** (`pool.map`) while fetching in parallel.
- **Path confinement:** output templates are sanitised per-segment and the
  resolved path must stay under the output directory (no `../` escapes).


## Batch & TUI flow
`--batch-file`/`--from-queue` build `BatchItem`s; `batch.run_batch` executes
them (sequential or threaded, order-preserved results, failures isolated).
The TUI renders the same queue as cards (URL bar → toolbar → cards →
status footer) and reuses `run_batch` in a worker thread, updating item
progress via the downloader's progress callback. Queue JSON persists to
`--queue-file` so a batch survives closing the TUI.
