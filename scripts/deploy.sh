#!/usr/bin/env bash
# Deploy the current working copy to removable media and activate it.
#   scripts/deploy.sh <target-dir-on-removable-media> [note]
# The target becomes an active deployment (fresh deployment_id). No absolute
# paths are baked in; the tool detects its root at runtime.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:?usage: deploy.sh <target-dir-on-removable-media> [note]}"
NOTE="${2:-deployed $(date -u +%FT%TZ)}"
"$ROOT/scripts/_copy.sh" "$ROOT" "$DEST"
( cd "$DEST" && python3 -m deployment activate --note "$NOTE" )
echo "deployed and activated at: $DEST"
echo "run from there:  ( cd '$DEST' && python3 main.py ... )"
