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
