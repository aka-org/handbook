#!/bin/bash
# Marks the tmux window of a Claude Code session that is waiting for its
# person, so tmux's window list shows who waits:
#
#   0:driver  1:ops  2:!S  3:T
#
# Run by hooks in ~/.claude/settings.json with one argument:
#   tmux-mark.sh on    -- "Notification" (a permission prompt waiting ~6 s,
#                         or the session idle ~60 s after answering) and
#                         "Stop" (the session finished its turn): the
#                         window's name gets a leading "!";
#   tmux-mark.sh off   -- "UserPromptSubmit" (the person answered): the
#                         "!" is removed.
# Outside tmux (no $TMUX_PANE) it does nothing. It reads nothing from the
# hook's stdin, never fails the hook (always exits 0), and changes only the
# window's name.
[ -n "${TMUX_PANE:-}" ] || exit 0
cat >/dev/null
name=$(tmux display-message -p -t "$TMUX_PANE" '#{window_name}' 2>/dev/null) || exit 0
case "${1:-}" in
  on)  [ "${name#!}" = "$name" ] && tmux rename-window -t "$TMUX_PANE" "!$name" ;;
  off) [ "${name#!}" != "$name" ] && tmux rename-window -t "$TMUX_PANE" "${name#!}" ;;
esac
exit 0
