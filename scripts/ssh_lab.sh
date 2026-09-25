#!/usr/bin/env bash
# Manage an isolated SSH lab for M2-D integration tests (rootless podman).
# NOT for production. Known account only; bound to localhost high port.
set -euo pipefail

NAME=sshlab
PORT="${SSH_LAB_PORT:-2222}"
USER="${SSH_LAB_USER:-labuser}"
PASS="${SSH_LAB_VALID:-Passw0rd!}"
IMAGE=docker.io/linuxserver/openssh-server

case "${1:-}" in
  start)
    podman rm -f "$NAME" >/dev/null 2>&1 || true
    podman run -d --name "$NAME" -p "127.0.0.1:${PORT}:2222" \
      -e PASSWORD_ACCESS=true -e USER_NAME="$USER" -e USER_PASSWORD="$PASS" \
      -e PUID=1000 -e PGID=1000 "$IMAGE" >/dev/null
    echo "started $NAME on 127.0.0.1:${PORT} (user=${USER})"
    ;;
  stop)   podman rm -f "$NAME" >/dev/null 2>&1 && echo "stopped $NAME" ;;
  status) podman ps --filter "name=$NAME" --format '{{.Names}} {{.Status}} {{.Ports}}' ;;
  *) echo "usage: $0 {start|stop|status}"; exit 1 ;;
esac
