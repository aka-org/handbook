#!/bin/bash
# Tests for tools/tmux-mark.sh on a scratch tmux server (its own socket); the
# user's tmux is never touched. Prints ok / FAIL per case, exit 1 on a failure.
HERE=$(cd "$(dirname "$0")" && pwd)
M=$HERE/tmux-mark.sh
T=$(mktemp -d); trap 'tmux -L mm-test kill-server 2>/dev/null; rm -rf "$T"' EXIT
bad=0
check() { if [ "$2" = 0 ]; then echo "ok    $1"; else echo "FAIL  $1"; bad=1; fi; }
printf '#!/bin/sh\necho "[{\\"sessionId\\":\\"idle1\\",\\"status\\":\\"idle\\"},{\\"sessionId\\":\\"wait1\\",\\"status\\":\\"waiting\\"}]"\n' > "$T/claude"; chmod +x "$T/claude"
tmux -L mm-test new-session -d -s t -n win 'sleep 120' || exit 1
P=$(tmux -L mm-test list-panes -a -F '#{pane_id}')
sock=$(tmux -L mm-test display -p '#{socket_path}')
mark() { local arg=$1 in=${2:-{\}}; echo "$in" | PATH=$T:$PATH TMUX=$sock,1,0 TMUX_PANE=$P "$M" "$arg"; }
name() { tmux -L mm-test display -p -t "$P" '#{window_name}'; }
mark on; [ "$(name)" = '!win' ]; check "on marks a question" $?
mark "done"; [ "$(name)" = '+win' ]; check "a question closed with Esc: the turn's end turns '!' into '+'" $?
mark off; [ "$(name)" = win ]; check "off clears" $?
mark notify '{"session_id":"idle1"}'; [ "$(name)" = win ]; check "a notification reaching an idle session leaves no '!'" $?
mark notify '{"session_id":"wait1"}'; [ "$(name)" = '!win' ]; check "a notification to a waiting session marks '!'" $?
exit $bad
