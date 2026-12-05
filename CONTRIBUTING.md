# Contributing to VidDown

Thanks for helping with this educational media-downloader project.

## Setup
```sh
git clone https://github.com/kingjethro999/viddown.git
cd viddown
./scripts/install-hooks.sh   # every-commit version bump (see CLAUDE.md)
pip install -e .             # optional; also runs via `python3 -m viddown`
```

## Rules
- One logical change per commit, conventional messages. Small, revertable.
- Version bumps are automatic on every commit — never `--no-verify`.
- Tests before committing: `python3 -m unittest discover -s tests -v`
  (integration tests use a localhost stub server — never hit real sites).
- Python standard library only; don't add dependencies.
- Legal scope: publicly accessible media only; no DRM/paywall circumvention.
  See `docs/limitations-and-ethics.md` and `SECURITY.md`.
- Update `README.md`/`docs/` and `CHANGELOG.md` with user-visible changes.
