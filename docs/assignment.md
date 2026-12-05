# VidDown — project write-up (assignment notes)

## 1. Problem & objectives
Browsers stream modern video as adaptive-segment playlists (HLS/DASH) or
behind JavaScript players, so "save this public video" is rarely a simple
right-click download. Existing tools (yt-dlp) solve this with hundreds of
per-site extractors, but they are large, opaque to learners, and still
cannot (and should not) fetch everything — DRM, paywalls and login walls
refuse many requests outright.

**Objective:** build a readable, dependency-free CLI that downloads
publicly accessible media — direct files, HLS/DASH streams, and media
embedded in public pages — with resume, retries, format choice, subtitles,
and audio extraction, while being explicit about legal/ethical limits.

Success criteria: one command per task; playlists assembled correctly;
interrupted downloads resume; failures explain themselves; zero
circumvention features.

## 2. Background: how web video is delivered
- **Progressive files** (.mp4/.webm): one file, HTTP Range allows resume.
- **HLS (.m3u8):** a text playlist references small segments (.ts/fMP4);
  a *master* playlist lists variant streams (bitrate/resolution). The
  client downloads segments in order — that assembly is VidDown's job.
- **DASH (.mpd):** XML manifest; representations + SegmentTemplate
  (`$Number$`, timelines) or SegmentList describe segment URLs.
- **HTML pages:** players expose media via `<video>/<source>`, OpenGraph
  `og:video`, or script-embedded CDN URLs — heuristically extractable.
- **Encrypted variants** (EXT-X-KEY AES/SAMPLE-AES, Widevine) exist to
  enforce licences; downloading them means decryption = circumvention.

## 3. Design choices
- **Python standard library only** (`urllib`, `html.parser`, `xml.etree`,
  `tomllib`): installable anywhere Python ≥3.10 runs; every line auditable
  by an examiner — unlike a binary or a 50 MB extractor bundle.
- **Generic extraction, not per-site:** meta tags + media elements + links
  + bare-URL regex with dedupe/priority. Honest failure when a site needs
  JS execution or login (409-style clarity beats silent wrong downloads).
- **Correctness over cleverness:** `.part` files verified by byte count
  before rename; Content-Range validated on resume; segment order preserved
  under thread parallelism; output paths confined to the chosen directory.
- **No circumvention by design:** encrypted playlists refused in the parser,
  403s produce guidance (your UA/referer/your cookies), never bypass logic.

## 4. Implementation walkthrough
**Resolve:** `info.resolve_url_media` opens the URL, classifies by
extension/Content-Type, follows redirects; pages go to the HTML extractor,
playlists expand to format candidates (HLS variants / DASH representations).
**Select:** `--format best|worst|bestaudio|all|<index>|<id>` plus
`--playlist-items`, `--match-filter`, title regexes narrow the list.
**Download:** direct files stream with Range-resume + retries + optional
rate/size limits; HLS/DASH fetch init+segments (threaded, order-preserved)
to a `.part` file, then atomically rename. The download-archive records
finished URLs+format ids so batch re-runs skip completed work.
**Finish:** optional ffmpeg steps — audio extraction (quality 0–10),
subtitle conversion/embedding — and `--exec` post-download hooks.

## 5. Testing, limitations & conclusion
**Testing:** the suite runs against a localhost stub server (no internet):
range-resume byte equality, HLS media/master/byte-range assembly, DASH
template/list/timeline manifests, HTML extraction priority, cookie/referer
gates, 503 retry recovery, archive skipping, template confinement, and
every CLI flag family. CI repeats this on Linux/Windows/macOS ×
Python 3.10/3.13; CodeQL scans the Python. Real bugs found this way
included a referer-precedence flaw and an MPD SegmentList init lookup.

**Limitations:** JS-only players and bespoke site apps need per-site
extractors (out of scope, by design); separate HLS audio renditions are
parsed but not muxed; very large HTML pages are capped at 5 MiB for
extraction; encrypted streams are refused.

**Conclusion / future work:** VidDown demonstrates the full modern
streaming stack — playlist parsing, adaptive selection, resumable
transfer, and post-processing — in auditable stdlib Python. Natural
extensions: HLS audio-rendition muxing via ffmpeg, chapter/metadata
embedding, and a site-extractor plugin API. Ethics note: it is a tool
for content you have rights to; the code refuses DRM/paywall circumvention
by construction, not just by documentation.
