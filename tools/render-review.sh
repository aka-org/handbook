#!/bin/bash
# tools/render-review.sh FILE.md PROJECT PHASE [--open]
#
# Renders a review file for the owner (the handbook's rule on review
# material; workstation.md, "Review files"): FILE.md becomes
# <STORE_DIR>/<PROJECT>/<PHASE>/<name>.html, with a light and dark
# stylesheet and GitHub-style tables, and its URL on the store server
# (http://localhost:<STORE_PORT>/<PROJECT>/<PHASE>/<name>.html) is printed.
# With --open it is also opened in the Windows browser through cmd.exe
# (not on PATH under WSL, so called by its full path).
#
# The Markdown is converted by `marked` (pinned below) in a node:26-alpine
# container, since no Markdown package is installed on the host; the file
# goes in on stdin and the HTML comes back on stdout, so the container
# mounts nothing. Re-run after every edit of FILE.md: the HTML is a copy.
#
# Reads FILE.md and the workstation config (tools/config.sh: STORE_DIR,
# STORE_PORT). Writes only the one HTML file. Needs docker.
set -u
MARKED=marked@18.3.0
[ $# -ge 3 ] || { sed -n 2p "$0" | sed 's/^# //' >&2; exit 2; }
SRC=$1 PROJECT=$2 PHASE=$3 OPEN=${4:-}
HERE=$(cd "$(dirname "$0")/.." && pwd)
. "$HERE/tools/config.sh"
[ -f "$SRC" ] || { echo "no such file: $SRC" >&2; exit 2; }
name=$(basename "$SRC" .md)
out_dir="$STORE_DIR/$PROJECT/$PHASE"
mkdir -p "$out_dir"
title=$(grep -m1 '^# ' "$SRC" | sed 's/^# //; s/&/\&amp;/g; s/</\&lt;/g')
body=$(docker run --rm -i -e NPM_CONFIG_UPDATE_NOTIFIER=false node:26-alpine npx -y "$MARKED" --gfm < "$SRC") || { echo "marked failed" >&2; exit 1; }
cat > "$out_dir/$name.html.tmp" <<EOF
<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>${title:-$name}</title><style>
:root{--bg:#fff;--fg:#1d2330;--muted:#5b6475;--line:#d9dee8;--head:#f2f4f8;--accent:#6b4fd8}
@media (prefers-color-scheme:dark){:root{--bg:#141823;--fg:#e6e9f0;--muted:#9aa3b5;--line:#2b3244;--head:#1c2230;--accent:#a996ff}}
body{background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;max-width:1100px;margin:0 auto;padding:24px 16px}
h1{font-size:1.6em;margin-top:0}h2{margin-top:2em;border-bottom:1px solid var(--line);padding-bottom:.3em}
code{background:var(--head);padding:1px 5px;border-radius:4px;font-size:.92em}
pre code{display:block;padding:10px;white-space:pre-wrap}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:.93em}
th,td{border:1px solid var(--line);padding:7px 9px;vertical-align:top;text-align:left}
th{background:var(--head)}strong{color:var(--accent)}a{color:var(--accent)}
</style></head><body>
$body
</body></html>
EOF
mv "$out_dir/$name.html.tmp" "$out_dir/$name.html"
url="http://localhost:$STORE_PORT/$PROJECT/$PHASE/$name.html"
echo "$url"
if [ "$OPEN" = --open ]; then
  /mnt/c/Windows/System32/cmd.exe /c start "$url" >/dev/null 2>&1 || echo "could not open the browser; open $url" >&2
fi
