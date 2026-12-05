"""`python -m viddown` — delegates to the full CLI."""
from .cli import main
if __name__ == "__main__":
    raise SystemExit(main())
