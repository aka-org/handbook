#!/bin/bash
# tools/usage.sh -- every Claude Code session's context use and the
# subscription's usage, from the files tools/statusline.sh writes
# (~/.local/state/claude-usage/*.json, one per session, refreshed while it
# runs):
#
#   SESSION   CONTEXT  UPDATED
#   driver        41%  2 min ago
#   S             63%  now
#   plan: 5-hour 23% (resets 18:40) · 7-day 61% (resets Mon 09:00)
#
# The plan's figures are the same for every session of the account; the
# newest file's are shown. A session whose file is over a day old is
# left out. Read-only. Needs jq.
#
# tools/usage.sh --tokens [args]  prints instead each session's tokens
# (fresh input, cache-write, cache-read, output, turns) from the session
# transcripts, for named sessions or a time range: the arguments are
# tools/usage-sessions.py's (`--tokens adhoc-checks`, `--tokens --since
# 2026-11-26T21:00 --until 2026-11-27T00:00`, `--project DIR`).
# `--tokens --flow` prints instead how each session's context ran (fresh-start
# cost, the context at unit ends, handoffs and stops, cold resumes, ticks) and
# the break-even rule it tests; `--flow --line NAME` is the one status-file line.
# `--tokens --units NAME` splits a session's tokens at its commits, with each
# unit's share of the week; `--tokens --fit` prints the weighted tokens one
# point of the week costs, fitted from this script's own past readings.
if [ "${1:-}" = --tokens ]; then shift; exec python3 "$(dirname "$0")/usage-sessions.py" "$@"; fi
dir=${CLAUDE_USAGE_DIR:-$HOME/.local/state/claude-usage}
now=$(date +%s)
ago() { local s=$(( now - $1 )); if [ $s -lt 60 ]; then echo now; elif [ $s -lt 3600 ]; then echo "$((s/60)) min ago"; else echo "$((s/3600)) h ago"; fi; }
shopt -s nullglob
files=("$dir"/*.json)
[ ${#files[@]} -gt 0 ] || { echo "no session has written $dir yet"; exit 0; }
printf '%-22s %8s  %s\n' SESSION CONTEXT UPDATED
newest=""; newest_t=0
for f in "${files[@]}"; do
  t=$(jq -r '.written_at // 0' "$f"); [ $((now - t)) -gt 86400 ] && continue
  name=$(basename "$f" .json)
  ctx=$(jq -r 'select(.context_window.current_usage != null and .context_window.used_percentage != 0) | .context_window.current_usage | ((.input_tokens // 0) + (.cache_read_input_tokens // 0) + (.cache_creation_input_tokens // 0)) / 1000 | floor' "$f")
  printf '%-22s %8s  %s\n' "$name" "${ctx:+${ctx}k}" "$(ago "$t")"
  if [ "$t" -gt "$newest_t" ] && jq -e '.rate_limits' "$f" >/dev/null 2>&1; then newest=$f; newest_t=$t; fi
done
if [ -n "$newest" ]; then
  jq -r '.rate_limits
    | [ (if .five_hour then "5-hour \(.five_hour.used_percentage|floor)% (resets \(.five_hour.resets_at|floor|strflocaltime("%H:%M")))" else empty end),
        (if .seven_day then "7-day \(.seven_day.used_percentage|floor)% (resets \(.seven_day.resets_at|floor|strflocaltime("%a %H:%M")))" else empty end) ]
    | "plan: " + join(" · ")' "$newest"
else
  echo "plan: no figures yet (they arrive after a session's first answer)"
fi
