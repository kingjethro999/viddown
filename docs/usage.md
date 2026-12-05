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
viddown -P ~/Videos -o '%(title)s-consider.%(ext)s' URL
viddown -P ~/Videos -o 'series/' URL              # trailing slash = directory
viddown --restrict-filenames URL                  # ASCII-safe names
viddown --download-archive archive.txt URL        # skip finished URLs on re-runs
viddown --break-on-existing --download-archive archive.txt URL
```
Interrupted downloads keep a `.part` file; re-running resumes via HTTP
Range (disable with `--no-resume`).
