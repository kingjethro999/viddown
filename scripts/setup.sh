#!/bin/sh
set -e
./scripts/install-hooks.sh
if command -v pip3 >/dev/null 2>&1; then
  pip3 install -e . || echo "pip install failed — run without installing: python3 -m viddown --help"
else
  echo "pip3 not found — run without installing: python3 -m viddown --help"
fi
echo "Done. Try: python3 -m viddown --help"
