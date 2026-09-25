#!/usr/bin/env bash
# Back up the project to another location as an INERT copy (no active
# deployment marker), so a backup cannot itself run until restored+activated.
#   scripts/backup.sh <backup-dir>
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:?usage: backup.sh <backup-dir>}"
"$ROOT/scripts/_copy.sh" "$ROOT" "$DEST"
# _excludes.txt already omits deployment.json, so the backup is inert.
echo "backup written (inert, not activated): $DEST"
