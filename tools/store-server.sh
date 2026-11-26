#!/bin/bash
# tools/store-server.sh
#
# Serves the owner's store (STORE_DIR, tools/config.sh) over HTTP on
# 127.0.0.1:STORE_PORT -- loopback only, read-only, plain files -- so the
# Windows browser reads the rendered reviews and the notes archive at
# http://localhost:<STORE_PORT>/<project>/<phase>/<file>.html (WSL 2 forwards
# localhost to Windows). Started by the launcher in a tmux window named
# `store` when a project's tmux session starts; when something already
# answers on the port (another project's window) it says so and exits, so
# one server serves every project.
#
# Reads: the files under STORE_DIR (it creates the directory when missing).
# Writes: nothing.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/config.sh"
mkdir -p "$STORE_DIR"
if (exec 3<>"/dev/tcp/127.0.0.1/$STORE_PORT") 2>/dev/null; then
  echo "something already answers on 127.0.0.1:$STORE_PORT; the store is served there"
  exit 0
fi
echo "serving $STORE_DIR at http://localhost:$STORE_PORT/ (Ctrl-C to stop)"
exec python3 -m http.server --bind 127.0.0.1 "$STORE_PORT" --directory "$STORE_DIR"
