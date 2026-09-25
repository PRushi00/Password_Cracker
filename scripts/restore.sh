#!/usr/bin/env bash
# Restore a backup to a replacement USB / target and activate it there.
#   scripts/restore.sh <backup-dir> <target-dir-on-removable-media> [note]
set -euo pipefail
SRC="${1:?usage: restore.sh <backup-dir> <target-dir> [note]}"
DEST="${2:?usage: restore.sh <backup-dir> <target-dir> [note]}"
NOTE="${3:-restored $(date -u +%FT%TZ)}"
HERE="$(cd "$(dirname "$0")" && pwd)"
"$HERE/_copy.sh" "$SRC" "$DEST"
( cd "$DEST" && python3 -m deployment activate --note "$NOTE" )
echo "restored and activated at: $DEST"
