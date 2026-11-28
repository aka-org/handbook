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
# A "+" that turns into "!" or is cleared by typing therefore keeps the
# yellow while the context stays over the figure. PostToolUse runs on every
# tool call, so "off" costs one tmux query and changes only a marked window.
# Outside tmux (no $TMUX_PANE) it does nothing. It reads nothing from the
# hook's stdin, never fails the hook (always exits 0), and changes only the
# window's name, @fresh and its style.
[ -n "${TMUX_PANE:-}" ] || exit 0
cat >/dev/null
FRESH_STYLE='fg=black,bg=colour229'
DONE_STYLE='fg=black,bg=colour157'
info=$(tmux display-message -p -t "$TMUX_PANE" '#{window_name}|#{@fresh}' 2>/dev/null) || exit 0
name=${info%|*}; fresh=${info##*|}
bare=${name#[+!]}
# Sets the window's style from its name and @fresh (the rule above).
paint() {
  case "$1" in
    '!'*) tmux set-window-option -u -t "$TMUX_PANE" window-status-style ;;
    *) if [ -n "$2" ]; then tmux set-window-option -t "$TMUX_PANE" window-status-style "$FRESH_STYLE"
       elif [ "${1#+}" != "$1" ]; then tmux set-window-option -t "$TMUX_PANE" window-status-style "$DONE_STYLE"
       else tmux set-window-option -u -t "$TMUX_PANE" window-status-style; fi ;;
  esac 2>/dev/null
}
case "${1:-}" in
  on)   if [ "${name#!}" = "$name" ]; then tmux rename-window -t "$TMUX_PANE" "!$bare"; paint "!$bare" "$fresh"; fi ;;
  done) if [ "$bare" = "$name" ]; then tmux rename-window -t "$TMUX_PANE" "+$name"; paint "+$name" "$fresh"; fi ;;
  off)  if [ "$bare" != "$name" ]; then tmux rename-window -t "$TMUX_PANE" "$bare"; paint "$bare" "$fresh"; fi ;;
  fresh) case "${2:-}" in
      on)  [ -n "$fresh" ] || { tmux set-window-option -t "$TMUX_PANE" @fresh 1; paint "$name" 1; } ;;
      off) [ -z "$fresh" ] || { tmux set-window-option -u -t "$TMUX_PANE" @fresh; paint "$name" ""; } ;;
    esac ;;
esac 2>/dev/null
exit 0
