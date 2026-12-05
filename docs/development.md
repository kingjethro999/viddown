# Development & releasing

```sh
./scripts/setup.sh   # hooks + editable install
python3 -m unittest discover -s tests -v
make check           # tests + compileall + version check
```

## Versioning & commits (`CLAUDE.md` is normative)
Every commit auto-bumps `VERSION` by 0.0.1 via hook (0.0.9→0.1.0,
0.99.9→1.0.0); one logical change per commit; never `--no-verify`.

## Testing
Integration tests run against `tests/server_fixture.py`, a localhost stub
serving pages, range-resume files, HLS (master/media/byte-range), DASH
(template/list/timeline), cookies/referer gates, flaky 503s. Never add
tests that hit the real internet.

## CI/CD
`CI`: Linux/Windows/macOS × Python 3.10/3.13, install, unittest, compile;
final `CI` job gates `main` protection. CodeQL (Python), Dependabot weekly.
Release: tag `v$(cat VERSION)` matching `VERSION` file →
workflow verifies equality, builds sdist+wheel, publishes GitHub release:
```sh
git tag -a "v$(cat VERSION)" -m "v$(cat VERSION)"
git push origin "v$(cat VERSION)"
```
