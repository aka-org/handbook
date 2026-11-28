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
#   tmux-mark.sh done  -- "Stop" (the turn ended): a leading "+", unless the
#                         window already carries a mark;
#   tmux-mark.sh off   -- "UserPromptSubmit" (the person typed) and
#                         "PostToolUse" (a tool ran, so an approved prompt
#                         is answered): the "!" or "+" is removed.
# PostToolUse runs on every tool call, so "off" costs one tmux query and
# renames only a marked window. Outside tmux (no $TMUX_PANE) it does
# nothing. It reads nothing from the hook's stdin, never fails the hook
# (always exits 0), and changes only the window's name.
[ -n "${TMUX_PANE:-}" ] || exit 0
cat >/dev/null
name=$(tmux display-message -p -t "$TMUX_PANE" '#{window_name}' 2>/dev/null) || exit 0
bare=${name#[+!]}
case "${1:-}" in
  on)   [ "${name#!}" = "$name" ] && tmux rename-window -t "$TMUX_PANE" "!$bare" ;;
  done) [ "$bare" = "$name" ] && tmux rename-window -t "$TMUX_PANE" "+$name" ;;
  off)  [ "$bare" != "$name" ] && tmux rename-window -t "$TMUX_PANE" "$bare" ;;
esac
exit 0
