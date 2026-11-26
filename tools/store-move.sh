#!/bin/bash
# tools/store-move.sh [--apply] PROJECT [--archive DIR] [--renders DIR]
#
# Copies a project's existing reading files into the store's layout
# (tools/config.sh, STORE_DIR):
#   - the notes archive (default ~/<PROJECT>-notes-archive) to
#     <STORE_DIR>/<PROJECT>/archive/;
#   - each folder of the Windows-side review folder (default the one
#     /mnt/c/Users/*/Documents/Claudestore finds) to
#     <STORE_DIR>/<PROJECT>/<folder>/ (phaseQ, phaseR, ...).
# Without --apply it prints what it would copy (rsync's dry run) and
# changes nothing. It only copies: the originals stay, for the owner to
# delete once the copies are checked. Safe to run twice (rsync skips what
# is there and identical).
#
# Reads: the two source folders. Writes (only with --apply): under
# <STORE_DIR>/<PROJECT>/.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
APPLY=false; PROJECT=""; ARCHIVE=""; RENDERS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) APPLY=true ;;
    --archive) shift; ARCHIVE=${1:-} ;;
    --renders) shift; RENDERS=${1:-} ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) PROJECT=$1 ;;
  esac
  shift
done
[ -n "$PROJECT" ] || { echo "usage: $0 [--apply] PROJECT [--archive DIR] [--renders DIR]" >&2; exit 2; }
export PROJECT
. "$HERE/config.sh"
[ -n "$ARCHIVE" ] || ARCHIVE=$HOME/$PROJECT-notes-archive
if [ -z "$RENDERS" ]; then
  RENDERS=$(compgen -G "/mnt/c/Users/*/Documents/Claudestore" | head -1)
fi
DEST=$STORE_DIR/$PROJECT
flags=(-a --itemize-changes)
$APPLY || flags+=(--dry-run)
$APPLY && mkdir -p "$DEST/archive"
copied=0
if [ -d "$ARCHIVE" ]; then
  echo "== archive: $ARCHIVE/ -> $DEST/archive/"
  rsync "${flags[@]}" "$ARCHIVE/" "$DEST/archive/" | grep -v '^\.' | sed 's/^/  /'
  copied=1
else
  echo "no archive at $ARCHIVE (skipped)"
fi
if [ -n "$RENDERS" ] && [ -d "$RENDERS" ]; then
  for d in "$RENDERS"/*/; do
    [ -d "$d" ] || continue
    n=$(basename "$d")
    echo "== renders: $d -> $DEST/$n/"
    $APPLY && mkdir -p "$DEST/$n"
    rsync "${flags[@]}" "$d" "$DEST/$n/" | grep -v '^\.' | sed 's/^/  /'
    copied=1
  done
else
  echo "no review folder found (skipped)"
fi
$APPLY || echo "dry run: nothing copied; run again with --apply. The originals are never touched."
[ $copied = 1 ] || exit 1
