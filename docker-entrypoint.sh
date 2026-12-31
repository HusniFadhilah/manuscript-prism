#!/bin/sh
# Start the server as the unprivileged "prism" user, on the port the host provides.
set -eu
# Railway reports where its volume is mounted; use it so data survives redeploys.
export PRISM_DATA_DIR="${RAILWAY_VOLUME_MOUNT_PATH:-${PRISM_DATA_DIR:-/data}}"
if [ -n "${RAILWAY_PROJECT_ID:-}" ] && [ -z "${RAILWAY_VOLUME_MOUNT_PATH:-}" ]; then
  echo "WARNING: no volume attached. Uploaded data will be lost on the next deploy." >&2
fi
mkdir -p "$PRISM_DATA_DIR"
# A single worker: audit jobs are tracked in process memory.
set -- uvicorn prism.api:app --host 0.0.0.0 --port "${PORT:-8000}"
if [ "$(id -u)" = "0" ]; then
  # Volumes are mounted owned by root; hand this one to the app user, then drop root.
  chown -R prism: "$PRISM_DATA_DIR"
  export HOME=/tmp
  exec setpriv --reuid=prism --regid=prism --init-groups "$@"
fi
exec "$@"
