#!/bin/bash
# The status line of every Claude Code session (~/.claude/settings.json,
# "statusLine"): one line under the prompt box,
#
#   S · Opus 5.5 · ctx 270k · 5h 23% (resets 18:40) · week 61%
#
# the session's name, the model, the context in tokens -- what every model call (each tool step, not only each prompt)
# reads again. Once it reaches FRESH_CONTEXT_K thousand tokens (default 200,
# about four times a fresh start's ~45k; sessions.md "Starting, stopping,
# resuming") the session's tmux window turns yellow (tools/tmux-mark.sh
# fresh); outside tmux the line adds "fresh?" instead,
# and the subscription's 5-hour and weekly usage with the 5-hour window's
# reset time (local time). Claude Code passes the session's state as JSON
# on stdin (`session_name`, `model.display_name`,
# `context_window.current_usage`, `rate_limits.five_hour` and
# `.seven_day` with `used_percentage` and `resets_at` in epoch seconds);
# `context_window.used_percentage` is not shown: it does not match
# `context_window_size` (measured: 79,258 tokens with a size of 1,000,000
# read 20%, 60,664 read 15%, as if against ~400k), so the line counts tokens;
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
have=$(get .context_window.current_usage)
if [ -n "$have" ]; then
  k=$(jq -r '.context_window.current_usage | ((.input_tokens // 0) + (.cache_read_input_tokens // 0) + (.cache_creation_input_tokens // 0)) / 1000 | floor' <<<"$in" 2>/dev/null)
  if [ -n "$k" ] && [ "$k" -gt 0 ] 2>/dev/null; then
    # Over the figure: inside tmux the window's tab turns yellow (tools/tmux-mark.sh);
    # outside it the line says so.
    hint=""; mark=off
    if [ "$k" -ge "${FRESH_CONTEXT_K:-200}" ]; then
      mark=on; [ -n "${TMUX_PANE:-}" ] || hint=" fresh?"
    fi
    [ -n "${TMUX_PANE:-}" ] && "$(dirname "$0")/tmux-mark.sh" fresh $mark </dev/null >/dev/null 2>&1
    parts+=("ctx ${k}k$hint")
  fi
fi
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
