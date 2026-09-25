#!/usr/bin/env bash
# Manage an isolated Samba lab for M2-B integration tests (rootless podman).
# NOT for production. Known account only; bound to localhost high port.
set -euo pipefail

NAME=smblab
PORT="${SMB_LAB_PORT:-4450}"
USER="${SMB_LAB_USER:-labuser}"
PASS="${SMB_LAB_VALID:-Passw0rd!}"
IMAGE=docker.io/dperson/samba

case "${1:-}" in
  start)
    podman rm -f "$NAME" >/dev/null 2>&1 || true
    podman run -d --name "$NAME" -p "127.0.0.1:${PORT}:445" "$IMAGE" \
      -u "${USER};${PASS}" \
      -s "public;/share;yes;no;yes;${USER}" -p >/dev/null
    echo "started $NAME on 127.0.0.1:${PORT} (user=${USER})"
    ;;
  stop)   podman rm -f "$NAME" >/dev/null 2>&1 && echo "stopped $NAME" ;;
  status) podman ps --filter "name=$NAME" --format '{{.Names}} {{.Status}} {{.Ports}}' ;;
  *) echo "usage: $0 {start|stop|status}"; exit 1 ;;
esac
