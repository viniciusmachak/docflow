#!/bin/sh
# Container entrypoint. Hosts such as Render mount persistent disks owned by root,
# so the non-root app user could not write uploads. When started as root, fix the
# storage directory's ownership, then drop privileges and run the command as appuser.
set -eu

if [ "$(id -u)" = "0" ]; then
    STORAGE_PATH="${STORAGE_DIR:-storage}"
    mkdir -p "$STORAGE_PATH"
    # Only touch files with the wrong owner, so restarts stay fast on large disks.
    find "$STORAGE_PATH" ! -user appuser -exec chown appuser:appuser {} +
    exec setpriv --reuid=appuser --regid=appuser --init-groups -- "$@"
fi

exec "$@"
