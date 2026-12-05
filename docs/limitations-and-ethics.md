# Limitations, ethics & legal scope

## What VidDown will and will not do
**Will:** download direct media URLs; assemble public HLS/DASH streams;
extract media embedded in public pages; resume, retry, convert audio /
subtitles with ffmpeg — for content you own or may download.

**Will not:** decrypt DRM (Widevine/FairPlay/PlayReady, SAMPLE-AES),
bypass paywalls or login walls, solve CAPTCHAs/bot challenges, steal or
replay anyone else's session, or impersonate users/browsers to deceive a
site. Encrypted playlists and 401/403 responses stop with a clear error.

## Why some sites "don't work" (and shouldn't be forced)
- **JS-only players:** the media URL is generated at runtime; the static
  HTML contains nothing to extract. A real extractor needs site-specific
  reverse engineering — brittle and often against site terms.
- **Login/geo/paywall gates:** access controls, not bugs. `--cookies`
  exists so *your own* logged-in sessions work where the site permits it.
- **DRM:** decryption circumvention is illegal in many jurisdictions
  (e.g. DMCA §1201) regardless of intent. Not attempted, period.
- **403 anti-bot:** try honest knobs first — `--user-agent firefox`,
  `--referer`, `--cookies` (your export), `--proxy` (your own exit) —
  and accept a refusal if the site insists.

## Your responsibility
Download only what you own, what's public-domain/CC, or what the site's
terms + applicable law clearly allow for offline/personal use. Respect
creators: don't re-upload, redistribute, or monetise others' work.
This tool is for learning, interoperability, and personal archiving of
content you have rights to.
