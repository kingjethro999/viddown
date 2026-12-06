#!/bin/sh
# VidDown installer for Linux/macOS.
# Creates an isolated venv (no sudo, no system-python breakage) and links
# the `viddown` command into ~/.local/bin.
#   ./install.sh              install / reinstall (editable, from this checkout)
#   ./install.sh --uninstall  remove the ~/.local/bin entry (keeps the venv)
#   ./install.sh --uninstall --purge   also delete the venv
# Env overrides: VIDOWN_VENV, VIDOWN_BIN_DIR
set -eu

APP_NAME="viddown"
ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
VENV_DIR="${VIDDOWN_VENV:-$HOME/.local/share/viddown-venv}"
BIN_DIR="${VIDDOWN_BIN_DIR:-$HOME/.local/bin}"

usage() {
  echo "Usage: $0 [--uninstall [--purge]]"
}

uninstall=0; purge=0
for arg in "$@"; do
  case "$arg" in
    --uninstall) uninstall=1 ;;
    --purge) purge=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; usage >&2; exit 2 ;;
  esac
done

if [ "$uninstall" = 1 ]; then
  rm -f "$BIN_DIR/$APP_NAME"
  echo "Removed $BIN_DIR/$APP_NAME"
  if [ "$purge" = 1 ]; then rm -rf "$VENV_DIR"; echo "Removed venv $VENV_DIR"; fi
  exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 not found. Install Python >= 3.10 first." >&2; exit 1
fi
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' \
  || { echo "error: Python >= 3.10 is required (found: $(python3 --version 2>&1))." >&2; exit 1; }

if [ ! -x "$VENV_DIR/bin/python" ]; then
  echo "Creating venv at $VENV_DIR ..."
  python3 -m venv "$VENV_DIR"
fi

echo "Installing $APP_NAME (editable) from $ROOT_DIR ..."
"$VENV_DIR/bin/pip" install --quiet -e "$ROOT_DIR"

mkdir -p "$BIN_DIR"
ln -sf "$VENV_DIR/bin/$APP_NAME" "$BIN_DIR/$APP_NAME"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "note: $BIN_DIR is not on your PATH. Add it, e.g.:"; echo "  export PATH=\"$BIN_DIR:\$PATH\"" ;;
esac

"$BIN_DIR/$APP_NAME" --version
echo "Installed: $BIN_DIR/$APP_NAME (venv: $VENV_DIR)"
echo "Try: $APP_NAME --help   |   uninstall with: ./install.sh --uninstall"
