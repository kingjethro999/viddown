#!/bin/sh
# Run VidDown from a checkout without installing: ./viddown.sh --help
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHONPATH="$DIR${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
exec python3 -m viddown "$@"
