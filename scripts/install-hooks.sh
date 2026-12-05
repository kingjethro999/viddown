#!/bin/sh
set -e
git config core.hooksPath .githooks
chmod +x .githooks/pre-commit scripts/bump_version.py scripts/install-hooks.sh
echo "Hooks installed: git config core.hooksPath = .githooks"
