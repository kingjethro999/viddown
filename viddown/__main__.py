"""`python -m viddown` entry point (full CLI lands in viddown/cli.py)."""
from viddown import __version__
def main() -> int:
    print(f"viddown {__version__} — run `viddown --help` (see README)")
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
