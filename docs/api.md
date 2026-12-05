# Interfaces: --dump-json, --write-info-json, config, templates

## `--dump-json` / info JSON shape
```json
{"webpage_url": "https://example.com/watch", "title": "Stub Video",
 "headers": {"Referer": "https://example.com/watch"},
 "candidates": [{"url": "https://cdn.example.com/v.mp4", "kind": "video",
   "title": "Stub Video", "ext": "mp4", "format_id": "2", "protocol": "media",
   "width": null, "height": null, "tbr": null, "mime_type": null,
   "duration": null, "source": "page", "language": null}]}
```
`protocol` values: `https` (direct), `m3u8_native` (HLS variant URL),
`http_dash_segments` (candidate.url is the .mpd; format_id is `dash-<repId>`).
`--write-info-json` writes the same shape to `<title>.info.json`.

## Config file (`~/.config/viddown/config.toml`, `VIDDOWN_HOME` overrides dir)
Flat keys (a `[download]` section is also accepted and flattened):
```toml
output_dir = "downloads"
user_agent = "firefox"        # preset name or full UA string
proxy = "http://127.0.0.1:7890"
cookies = "/home/you/cookies.txt"
retries = 3
timeout = 15.0
quiet = false
```
CLI flags always win over config. `--config PATH` uses another file,
`--ignore-config` uses none. Python 3.10 uses the built-in flat parser;
3.11+ uses tomllib.

## Output templates
Fields: `%(title)s %(id)s %(ext)s %(index)d %(kind)s %(url)s %(width)s %(height)s`
(widths like `%(index)02d` work). A template ending in `/` is a directory
containing `<title>.<ext>`. Templates can't escape `-P` (sanitised per segment).
