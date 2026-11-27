#!/bin/bash
# The status line of every Claude Code session (~/.claude/settings.json,
# "statusLine"): one line under the prompt box,
#
#   S · Opus 5.5 · ctx 41% · 5h 23% (resets 18:40) · week 61%
#
# the session's name, the model, how much of the context window is used,
# and the subscription's 5-hour and weekly usage with the 5-hour window's
# reset time (local time). Claude Code passes the session's state as JSON
# on stdin (`session_name`, `model.display_name`,
# `context_window.used_percentage`, `rate_limits.five_hour` and
# `.seven_day` with `used_percentage` and `resets_at` in epoch seconds);
# a field it hasn't filled yet (early in a session, before the first
# answer) is left out of the line. The context figure is also left out
# when it is 0 or `context_window.current_usage` is null: the figure comes
# from the last answer's token counts, so a session whose last answer is
# gone (right after a compaction, or at its start) reads 0 while the
# window is not empty, and a missing figure is better than a wrong one
# (Claude Code's status-line documentation: `current_usage` is null, or all
# zeros after /compact, until the next API call; treat both as empty).
# Needs jq.
#
# It also saves that JSON, with the time it was written, to
# ~/.local/state/claude-usage/<session name, else id>.json, so
# `tools/usage.sh` can list every session's context and the plan's usage
# at once (Anthropic offers no usage API for a subscription). The settings'
# `refreshInterval` keeps the file current while a session sits idle.
in=$(cat)
state=${CLAUDE_USAGE_DIR:-$HOME/.local/state/claude-usage}
key=$(jq -r '.session_name // .session_id // empty' <<<"$in" 2>/dev/null | tr -c 'A-Za-z0-9._\n-' '_')
if [ -n "$key" ] && mkdir -p "$state" 2>/dev/null; then
  jq --argjson t "$(date +%s)" '. + {written_at: $t}' <<<"$in" > "$state/$key.json.tmp" 2>/dev/null \
    && mv "$state/$key.json.tmp" "$state/$key.json"
fi
get() { jq -r "$1 // empty" <<<"$in" 2>/dev/null; }
pct() { [ -n "$1" ] && printf '%.0f%%' "$1"; }

parts=()
name=$(get .session_name); [ -n "$name" ] && parts+=("$name")
model=$(get .model.display_name); [ -n "$model" ] && parts+=("$model")
ctx=$(get .context_window.used_percentage)
have=$(get .context_window.current_usage)
[ -n "$ctx" ] && [ -n "$have" ] && [ "${ctx%.*}" != 0 ] && parts+=("ctx $(pct "$ctx")")
five=$(get .rate_limits.five_hour.used_percentage)
if [ -n "$five" ]; then
  reset=$(get .rate_limits.five_hour.resets_at)
  at=$([ -n "$reset" ] && date -d "@${reset%.*}" +%H:%M 2>/dev/null)
  parts+=("5h $(pct "$five")${at:+ (resets $at)}")
fi
week=$(get .rate_limits.seven_day.used_percentage); [ -n "$week" ] && parts+=("week $(pct "$week")")

out=""
for p in "${parts[@]}"; do out+="${out:+ · }$p"; done
printf '%s\n' "$out"
