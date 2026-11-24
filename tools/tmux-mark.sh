#!/bin/bash
# Marks the tmux window of a Claude Code session that needs a choice from
# its person in that window, so tmux's window list shows who to answer:
#
#   0:driver  1:ops  2:!S  3:T
#
# Only a choice marks a window: a finished turn or informational output
# doesn't (that reaches the person through the driver). Run by hooks in
# ~/.claude/settings.json (claude/settings.json in this repository) with
# one argument:
#   tmux-mark.sh on    -- "Notification" of type permission_prompt (a
#                         permission prompt, or an AskUserQuestion dialog,
#                         waiting ~6 s) or elicitation_dialog (an MCP
#                         server asking for input): the window's name gets
#                         a leading "!";
#   tmux-mark.sh off   -- "UserPromptSubmit" (the person typed) and
#                         "PostToolUse" (a tool ran, so an approved prompt
#                         is answered): the "!" is removed.
# PostToolUse runs on every tool call, so "off" costs one tmux query and
# renames only a marked window. Outside tmux (no $TMUX_PANE) it does
# nothing. It reads nothing from the hook's stdin, never fails the hook
# (always exits 0), and changes only the window's name.
[ -n "${TMUX_PANE:-}" ] || exit 0
cat >/dev/null
name=$(tmux display-message -p -t "$TMUX_PANE" '#{window_name}' 2>/dev/null) || exit 0
case "${1:-}" in
  on)  [ "${name#!}" = "$name" ] && tmux rename-window -t "$TMUX_PANE" "!$name" ;;
  off) [ "${name#!}" != "$name" ] && tmux rename-window -t "$TMUX_PANE" "${name#!}" ;;
esac
exit 0
