#!/bin/bash
# tools/sessions-tests.sh -- checks of tools/sessions.sh on a scratch project.
# Reads: sessions.sh. Writes: a scratch directory under $TMPDIR, removed at the end.
HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
fail=0
ok() { if [ "$2" = 0 ]; then echo "ok    $1"; else echo "FAIL  $1"; fail=$((fail+1)); fi; }

mkdir -p "$T/repos/proj/notes"
git -C "$T/repos/proj" init -q
git -C "$T/repos/proj" -c user.email=a@b -c user.name=x commit -q --allow-empty -m i
echo "Role: worker" > "$T/repos/proj/notes/next_agent_brief_adhoc-x.md"

# A first start has a brief and no status file: no warning about a missing file.
err=$(HOME=$T REPOS_DIR=$T/repos "$HERE/sessions.sh" --dry-run "$T/repos/proj" adhoc-x 2>&1 >/dev/null)
echo "$err" | grep -q 'No such file'; ok "a first start without a status file prints no error" $((! $?))

# An oversized status file is still warned about.
mkdir -p "$T/repos/proj/notes/status"
head -c 7000 /dev/zero | tr '\0' x > "$T/repos/proj/notes/status/adhoc-x.md"
err=$(HOME=$T REPOS_DIR=$T/repos "$HERE/sessions.sh" --dry-run "$T/repos/proj" adhoc-x 2>&1 >/dev/null)
echo "$err" | grep -q 'status file is 7 KB'; ok "an over-6 KB status file is warned about" $?

# A new session's brief is linted: a finding is a warning, the start goes on.
echo "$err" | grep -q 'brief-lint'; ok "a brief without findings gives no brief-lint warning" $((! $?))
printf 'Role: worker\n\n## Units\n1. **A.** The backlog says 53.7 ms.\n' > "$T/repos/proj/notes/next_agent_brief_adhoc-x.md"
all=$(HOME=$T REPOS_DIR=$T/repos "$HERE/sessions.sh" --dry-run "$T/repos/proj" adhoc-x 2>&1)
echo "$all" | grep -q 'the brief has 2 brief-lint finding(s)'; ok "a brief's findings are counted in a warning" $?
echo "$all" | grep -q '^  line 4: .*53.7 ms'; ok "the warning shows a finding with its line" $?
echo "$all" | grep -q 'adhoc-x: starting'; ok "a brief with findings is still started" $?
echo "Role: worker" > "$T/repos/proj/notes/next_agent_brief_adhoc-x.md"

# The driver's first prompt names an absolute path.
fn=$(grep '^first_extra()' "$HERE/sessions.sh")
out=$(HANDBOOK=/h/book bash -c "$fn; first_extra driver")
case $out in *" /h/book/tools/state.sh watch "*) r=0 ;; *) r=1 ;; esac
ok "the driver's first prompt names the handbook's absolute state.sh" $r
out=$(HANDBOOK=/h/book bash -c "$fn; first_extra worker")
[ -z "$out" ]; ok "a worker's first prompt adds nothing" $?


# --fresh on a running session: the stop closes its window, so the window is looked up again after it.
awk '/--stop "\$name" "\$MAIN" \|\| exit 1/{f=1} f&&/find_window "\$name"/{r=1} /cap_ok "\$name" \|\| continue/{if(f)exit} END{exit !r}' "$HERE/sessions.sh"
ok "--fresh looks the window up again after stopping the running session" $?

# The exit dialog: answered "Exit and stop tasks" without --stop-tasks only when every task is the driver's state.sh watch.
fn=$(sed -n '/^watch_only()/,/^}/p' "$HERE/sessions.sh")
sh() { printf "/bin/bash -c source /home/u/.claude/shell-snapshots/snapshot-bash-1-x.sh 2>/dev/null || true && { 'eval' 'x' 2>/dev/null || :; } && eval '%s' < /dev/null && pwd -P >| /tmp/claude-ab-cwd\n" "$1"; }
TL='~'  # a command line as typed, its tilde unexpanded
wo() { bash -c "$fn; watch_only $1"; }
sh '/home/u/repos/handbook/tools/state.sh watch' | wo 1; ok "one task, the driver's watch: exits" $?
sh 'cd /home/u/repos/p && ~/repos/handbook/tools/state.sh watch' | wo 1; ok "the watch after a cd: exits" $?
{ sh "$TL/repos/handbook/tools/state.sh watch"; sh '/h/tools/state.sh watch'; } | wo 2; ok "two watches: exits" $?
{ sh "$TL/repos/handbook/tools/state.sh watch"; sh "$TL/repos/handbook/tools/wait.sh pr 3"; } | wo 2; ok "a watch and a PR wait: refuses" $((! $?))
sh "$TL/repos/handbook/tools/state.sh slot run heavy -- ./job.sh" | wo 1; ok "a heavy job through state.sh: refuses" $((! $?))
sh 'echo state.sh watch; sleep 900' | wo 1; ok "a command that only names the watch: refuses" $((! $?))
sh "$TL/repos/handbook/tools/state.sh watch" | wo 2; ok "the dialog lists a task with no shell (a subagent): refuses" $((! $?))
printf '' | wo 0; ok "no shell, no task: refuses" $((! $?))
{ sh "$TL/repos/handbook/tools/state.sh watch"; echo "node /usr/bin/mcp-server"; } | wo 1; ok "a non-shell child (an MCP server) is not a task" $?

# --fresh NAME --force stops through --stop --stop-tasks without asking; the refusals name it.
grep -q '"\$HERE/sessions.sh" --stop "\$name" --stop-tasks "\$MAIN"' "$HERE/sessions.sh"; ok "--fresh --force stops with --stop-tasks" $?
grep -q 'run --fresh \$name --force' "$HERE/sessions.sh"; ok "the --fresh refusal names --force" $?
grep -q 'or --fresh \$STOP --force' "$HERE/sessions.sh"; ok "the background-task refusal names --fresh --force" $?

# --peek: a stopped session's state, its status lines and its open questions, in one call; nothing written.
printf '# Status: adhoc-x\n\nUpdated: 2026-01-01 10:00 EET (u1)\n\nWaits on: the owner\n\n## Done\n- a\n\n## Waiting on the user\n- 1. pick A or B\n\n## Next\n- n\n' > "$T/repos/proj/notes/status/adhoc-x.md"
before=$(find "$T/repos/proj" -newer "$T/repos/proj/notes/status/adhoc-x.md" | wc -l)
out=$(HOME=$T REPOS_DIR=$T/repos TMUX="" CLAUDE_CMD=false "$HERE/sessions.sh" --peek adhoc-x "$T/repos/proj" 2>&1); rc=$?
[ $rc = 0 ] && printf '%s\n' "$out" | grep -qx '== adhoc-x: stopped; no window' \
  && printf '%s\n' "$out" | grep -qx 'Updated: 2026-01-01 10:00 EET (u1)' \
  && printf '%s\n' "$out" | grep -qx 'Waits on: the owner' \
  && printf '%s\n' "$out" | grep -qx -- '- 1. pick A or B' \
  && ! printf '%s\n' "$out" | grep -q -- '- n$'
ok "--peek prints the state, Updated, Waits on and the open questions only" $?
[ "$(find "$T/repos/proj" -newer "$T/repos/proj/notes/status/adhoc-x.md" | wc -l)" = "$before" ]; ok "--peek writes nothing in the project" $?
HOME=$T REPOS_DIR=$T/repos "$HERE/sessions.sh" --peek 2>/dev/null; [ $? = 2 ]; ok "--peek without a name is a usage error" $?

# The input box (screens as `capture-pane -p -e` gives them): typed text is read apart from the
# transcript; the dim placeholder of an empty box is not text (the driver read unsent text as the owner's).
eval "$(sed -n '/^pane_part() {/,/^}/p' "$HERE/sessions.sh")"
R=$(printf '─%.0s' $(seq 40)); E=$'\033'
screen() { printf '%s\n' "● the last reply" "" "$R" "$1" "${2:-}" "$R" "  ops · Opus" "  ⏵⏵ auto mode on"; }
[ "$(screen "${E}[39m❯ ${E}[2mTry \"how does <filepath> work?\"" | pane_part input)" = "" ]; ok "an empty box's dim placeholder is no input" $?
[ "$(screen "${E}[39m❯ w" | pane_part input)" = "w" ]; ok "a typed 'w' is read as the input" $?
[ "$(screen "❯ line one" "  line two" | pane_part input | tr '\n' '|')" = "line one|line two|" ]; ok "a two-line input is read whole" $?
[ "$(screen "❯ w" | pane_part transcript | grep -c 'w$')" = 0 ] && screen "❯ w" | pane_part transcript | grep -q 'the last reply'
ok "the transcript stops above the input box" $?
[ "$(printf 'plain\nscreen\n' | pane_part input)" = "" ] && [ "$(printf 'plain\nscreen\n' | pane_part transcript | wc -l)" = 2 ]
ok "a screen without a box: no input, the whole screen as transcript" $?
grep -q "C-e C-u" "$HERE/sessions.sh" && awk '/C-e C-u/{c=1} c && /pane_part input/{p=1} p && /-l .\/exit./{print 1; exit}' "$HERE/sessions.sh" | grep -q 1
ok "--stop clears the input line and checks it before typing /exit" $?
echo "$fail failed"; [ "$fail" = 0 ]
