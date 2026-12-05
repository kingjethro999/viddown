# Security policy

## Scope
VidDown downloads media over HTTP(S) to a user-chosen directory. It uses only
URLs/headers/cookies the user supplies; it never bypasses DRM, paywalls, or
login walls, and refuses encrypted streams with a clear error. Output paths
are confined by sanitised templates (no `../` escapes). Treat downloaded
files/playlists from untrusted sites as untrusted content.

## Reporting
Please do not open a public issue for vulnerabilities — use GitHub private
vulnerability reporting (Security tab) or contact the maintainer via the
GitHub profile. Include reproduction steps. We aim to acknowledge in 7 days.

## Supported versions
Latest `main` only, Python >= 3.10.
