#!/usr/bin/env bash
# Internal helper: copy a project tree with standard excludes.
# usage: _copy.sh <src> <dest>
set -euo pipefail
SRC="$1"; DEST="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$DEST"
if command -v rsync >/dev/null 2>&1; then
  rsync -a --delete --exclude-from="$HERE/_excludes.txt" "$SRC"/ "$DEST"/
else
  # portable fallback: tar with excludes
  ( cd "$SRC" && tar --exclude-from="$HERE/_excludes.txt" -cf - . ) | ( cd "$DEST" && tar -xf - )
fi
