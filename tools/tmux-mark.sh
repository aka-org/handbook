#!/bin/bash
# Marks the tmux window of a Claude Code session that waits on its person,
# so tmux's window list shows who to answer:
#
#   0:driver  1:ops  2:!S  3:+T
#
# "!" is a choice waiting (a prompt, a question); "+" a finished turn (the
# session's answer is there; it waits for the next prompt). Run by hooks in
# ~/.claude/settings.json (claude/settings.json in this repository) with
# one argument:
#   tmux-mark.sh on    -- "Notification" of type permission_prompt (a
#                         permission prompt, or an AskUserQuestion dialog,
#                         waiting ~6 s) or elicitation_dialog (an MCP
#                         server asking for input): the window's name gets
#                         a leading "!";
#                         Also "PreToolUse" of AskUserQuestion, so a
#                         question is marked as it opens; a "+" becomes "!";
#   tmux-mark.sh notify -- the same "Notification" hook, but the "!" is set only
#                         while `claude agents --json` shows the session not
#                         idle: a notification that reaches a session whose
#                         turn has ended (a cross-session message held for
#                         approval) left a "!" that no later hook cleared
#                         until the owner typed, a red tab with no prompt;
#   tmux-mark.sh done  -- "Stop" (the turn ended): a leading "+" (a "!"
#                         left by a prompt the person declined becomes "+",
#                         since no prompt waits once a turn has ended),
#                         unless the window is the one the person is looking
#                         at (current in an attached tmux session): they
#                         have seen the answer. It also sets the session's
#                         session-window-changed hook (slot [7]) to run
#                         "seen", so the "+" goes when the person switches
#                         to the window;
#   tmux-mark.sh seen WINDOW -- that hook, run by tmux with the window now
#                         current: its "+" is removed ("!" and @fresh stay);
#   tmux-mark.sh off   -- "UserPromptSubmit" (the person typed) and
#                         "PostToolUse" (a tool ran, so an approved prompt
#                         is answered): the "!" or "+" is removed.
#   tmux-mark.sh fresh on|off -- run by the status line (tools/statusline.sh)
#                         each time it draws: the session's context has
#                         reached FRESH_CONTEXT_K (a fresh start is due) or
#                         has not; kept in the window option @fresh.
#
# The tab's colour says the same from across the window list. One rule, in
# this order, applied after every change (the window's own
# window-status-style):
#   "!" in the name  red, drawn by ~/.tmux.conf from the name (workstation.md);
#                    this script sets no style then
#   @fresh set       black on pale yellow: finish the unit and start fresh
#   "+" in the name  black on pale green: the answer is there
#   otherwise        no style (unset)
# Red over yellow over green: a question always shows, a fresh start due
# shows until the context falls under the figure (only a fresh start does
# that), and a finished turn shows only when nothing else does. PostToolUse runs on every
# tool call, so "off" costs one tmux query and changes only a marked window.
# Outside tmux (no $TMUX_PANE, and no WINDOW for "seen") it does nothing. It
# reads the hook's JSON only to log why a window turned "!" (marks log), never fails the hook (always exits 0), and changes only the
# window's name, @fresh and its style (and appends to the marks log).
if [ "${1:-}" = seen ]; then
  T=${2:-}; [ -n "$T" ] || exit 0
else
  T=${TMUX_PANE:-}; [ -n "$T" ] || exit 0
  input=$(cat)
fi
FRESH_STYLE='fg=black,bg=colour229'
DONE_STYLE='fg=black,bg=colour157'
info=$(tmux display-message -p -t "$T" '#{window_name}|#{@fresh}|#{window_active}#{session_attached}|#{session_id}' 2>/dev/null) || exit 0
IFS='|' read -r name fresh looked sid <<<"$info"
bare=${name#[+!]}
# Sets the window's style from its name and @fresh (the rule above).
paint() {
  case "$1" in
    '!'*) tmux set-window-option -u -t "$T" window-status-style ;;
    *) if [ -n "$2" ]; then tmux set-window-option -t "$T" window-status-style "$FRESH_STYLE"
       elif [ "${1#+}" != "$1" ]; then tmux set-window-option -t "$T" window-status-style "$DONE_STYLE"
       else tmux set-window-option -u -t "$T" window-status-style; fi ;;
  esac 2>/dev/null
}
ACTION=${1:-}
# One line per change of mark in the marks log (MARK_LOG, default
# <STATE_DIR>/tmux-marks.log): when, window, old -> new name, the action, and
# for a "!" what the hook said (notification type and message), so a red tab
# with no prompt can be traced to its cause.
log_mark() {
  local why="" dir
  if [ "${1#!}" != "$1" ] && [ -n "${input:-}" ]; then
    why=$(python3 -c 'import json,sys
d = json.load(sys.stdin)
print(" ".join(str(d.get(k, "")) for k in ("hook_event_name", "notification_type", "tool_name", "message")).strip()[:160])' <<<"$input" 2>/dev/null)
  fi
  dir=${STATE_DIR:-$HOME/.local/state}
  printf '%s\t%s\t%s -> %s\t%s\t%s\n' "$(date '+%F %R %Z')" "$bare" "$name" "$1" "$ACTION" "$why" >> "${MARK_LOG:-$dir/tmux-marks.log}" 2>/dev/null
}
# Renames the window to $1 (when it differs) and paints it.
mark() { [ "$1" = "$name" ] || { log_mark "$1"; tmux rename-window -t "$T" "$1"; paint "$1" "$fresh"; }; }
case "${1:-}" in
  on)   mark "!$bare" ;;
  notify) sid_=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("session_id",""))' <<<"$input" 2>/dev/null)
        st=$(claude agents --json 2>/dev/null | python3 -c 'import json,sys
for a in json.load(sys.stdin):
    if a.get("sessionId") == sys.argv[1]: print(a.get("status", ""))' "$sid_" 2>/dev/null)
        [ "$st" = idle ] || mark "!$bare" ;;
  done) case "$looked" in 1[1-9]*) mark "$bare" ;; *) mark "+$bare" ;; esac
        tmux set-hook -t "$sid" 'session-window-changed[7]' \
          "run-shell -b '$(cd "$(dirname "$0")" && pwd)/tmux-mark.sh seen #{window_id}'" ;;
  seen) [ "${name#+}" = "$name" ] || mark "$bare" ;;
  off)  mark "$bare" ;;
  fresh) case "${2:-}" in
      on)  [ -n "$fresh" ] || { tmux set-window-option -t "$T" @fresh 1; paint "$name" 1; } ;;
      off) [ -z "$fresh" ] || { tmux set-window-option -u -t "$T" @fresh; paint "$name" ""; } ;;
    esac ;;
esac 2>/dev/null
exit 0
