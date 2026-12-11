#!/bin/bash
# tools/pr-watch-tests.sh -- runs tools/pr-watch.sh against a stand-in `gh`
# that returns prepared reads of a pull request, one per check, and checks
# each case's exit code and line. Needs nothing from GitHub. Exit 0 when
# every case holds.
set -u
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin"
# The stand-in: "gh api graphql ..." prints the next read from $PRW_READS
# (reads separated by "--" lines) and fails on a read that says FAIL.
cat >"$tmp/bin/gh" <<'EOF'
#!/bin/bash
[ "$1" = api ] || { echo aka-org/x; exit 0; }
i=$(cat "$PRW_DIR/i" 2>/dev/null || echo 0); echo $((i + 1)) >"$PRW_DIR/i"
r=$(awk -v k="$i" 'BEGIN{RS="--\n"} NR==k+1' "$PRW_READS")
[ -n "$r" ] || r=$(awk 'BEGIN{RS="--\n"} {last=$0} END{printf "%s", last}' "$PRW_READS")
[ "$r" != "FAIL"$'\n' ] && [ "$r" != FAIL ] || exit 1
printf '%s' "$r"
EOF
chmod +x "$tmp/bin/gh"
# Stand-ins for state.sh (logs its arguments) and tmux (the session's name).
# shellcheck disable=SC2016  # expanded by the stand-in, not here
printf '#!/bin/bash\necho "$*" >>"$PRW_DIR/events"\n' >"$tmp/bin/state"
printf '#!/bin/bash\necho proj\n' >"$tmp/bin/tmux"
chmod +x "$tmp/bin/state" "$tmp/bin/tmux"
pass=0; fail=0
# case NAME EXPECTED_EXIT EXPECTED_WORDS [ARGS...] -- reads on stdin
case_() {
  local name=$1 want=$2 words=$3; shift 3
  rm -f "$tmp/i" "$tmp/events"; cat >"$tmp/reads"
  out=$(PATH="$tmp/bin:$PATH" PRW_DIR=$tmp PRW_READS=$tmp/reads PR_WATCH_STATE=$tmp/bin/state \
    TMUX_PANE=${PRW_PANE:-} "$here/pr-watch.sh" -i 0 "$@" 7 2>&1)
  got=$?; last=$(tail -n1 <<<"$out")
  if [ "$got" = "$want" ] && grep -qF -- "$words" <<<"$last"; then pass=$((pass + 1)); echo "ok    $name (exit $got)"
  else fail=$((fail + 1)); echo "FAIL  $name: exit $got, want $want; last line: $last"; fi
}
# event_ NAME EXPECTED: the state.sh call the last case made ("" for none)
event_() {
  local got; got=$(cat "$tmp/events" 2>/dev/null)
  if [ "$got" = "$2" ]; then pass=$((pass + 1)); echo "ok    $1"
  else fail=$((fail + 1)); echo "FAIL  $1: state.sh got '$got', want '$2'"; fi
}
case_ "pending then green" 4 "green all 1 checks" <<'EOF'
S OPEN
M MERGEABLE
C pending optional ci
--
S OPEN
M MERGEABLE
C ok optional ci
EOF
case_ "optional red at the baseline is not news; then merged" 0 "#7 merged" <<'EOF'
S OPEN
M MERGEABLE
C red optional codeql
--
S OPEN
M MERGEABLE
C red optional codeql
--
S MERGED
M UNKNOWN
EOF
event_ "a merge writes a pr-merged event" "event pr-merged aka-org/x#7 merged"
PRW_PANE=%9 case_ "in tmux: merged" 0 "#7 merged" <<'EOF'
S MERGED
M UNKNOWN
EOF
event_ "in tmux the event goes to the tmux session's project" "-p proj event pr-merged aka-org/x#7 merged"
case_ "a check turns red, named as required" 3 "red ci (required)" <<'EOF'
S OPEN
M MERGEABLE
C pending required ci
--
S OPEN
M MERGEABLE
C red required ci
EOF
event_ "a red check writes a ci-red event" "event ci-red aka-org/x#7 ci (required)"
case_ "a required check red at the baseline is waited on: a re-run that passes is green" 4 "green all 1 checks" <<'EOF'
S OPEN
M MERGEABLE
C red required ci
--
S OPEN
M MERGEABLE
C pending required ci
--
S OPEN
M MERGEABLE
C ok required ci
EOF
case_ "a required check red at the baseline is named once on the watching line" 5 "timeout" -t 0 <<'EOF'
S OPEN
M MERGEABLE
C red required ci
EOF
if grep -qF "red at the start: ci (required)" <<<"$out"; then pass=$((pass + 1)); echo "ok    the watching line names it"
else fail=$((fail + 1)); echo "FAIL  the watching line lacks 'red at the start': $out"; fi
case_ "a baseline red required check, then another turns red" 3 "red lint (required)" <<'EOF'
S OPEN
M MERGEABLE
C red required ci
C pending required lint
--
S OPEN
M MERGEABLE
C red required ci
C red required lint
EOF
case_ "a baseline red required check, then merged" 0 "merged" <<'EOF'
S OPEN
M MERGEABLE
C red required ci
--
S MERGED
M MERGEABLE
C red required ci
EOF
case_ "conflict at the baseline" 2 "conflict" <<'EOF'
S OPEN
M CONFLICTING
EOF
case_ "conflict later" 2 "conflict" <<'EOF'
S OPEN
M MERGEABLE
--
S OPEN
M CONFLICTING
EOF
event_ "a conflict writes no event" ""
case_ "closed" 1 "closed" <<'EOF'
S CLOSED
M UNKNOWN
EOF
case_ "no checks, nothing changes: time-out" 5 "timeout" -t 0 <<'EOF'
S OPEN
M MERGEABLE
EOF
case_ "all green at the baseline is not news: time-out" 5 "timeout" -t 0 <<'EOF'
S OPEN
M MERGEABLE
C ok required ci
EOF
case_ "five failed reads" 6 "error" <<'EOF'
FAIL
EOF
# has_ NAME WORDS: the last case's whole output holds WORDS
has_() {
  if grep -qF -- "$2" <<<"$out"; then pass=$((pass + 1)); echo "ok    $1"
  else fail=$((fail + 1)); echo "FAIL  $1: no '$2' in: $out"; fi
}
case_ "-u: green is a line, not the end; then merged" 0 "#7 merged" -u <<'EOF'
S OPEN
M MERGEABLE
C pending required ci
--
S OPEN
M MERGEABLE
C ok required ci
--
S MERGED
M UNKNOWN
EOF
has_ "-u: the green line was printed" "green (waiting for the merge) all 1 checks"
case_ "-u: green, then a re-run turns red" 3 "red ci (required)" -u <<'EOF'
S OPEN
M MERGEABLE
C pending required ci
--
S OPEN
M MERGEABLE
C ok required ci
--
S OPEN
M MERGEABLE
C red required ci
EOF
case_ "-u: red at the start, then a re-run passes: still waits for the merge" 0 "#7 merged" -u <<'EOF'
S OPEN
M MERGEABLE
C red required ci
--
S OPEN
M MERGEABLE
C ok required ci
--
S MERGED
M UNKNOWN
EOF
# --once: one read, one line, the kind judged on that read alone.
case_ "--once: pending" 7 "pending OPEN, MERGEABLE, 2 checks, 1 not finished green, pending: ci (required)" --once <<'EOF'
S OPEN
M MERGEABLE
C pending required ci
C ok optional lint
EOF
if [ "$(grep -c . <<<"$out")" = 1 ] && [ "$(cat "$tmp/i")" = 1 ]; then pass=$((pass + 1)); echo "ok    --once: one line from one read"
else fail=$((fail + 1)); echo "FAIL  --once: $(grep -c . <<<"$out") lines from $(cat "$tmp/i") reads"; fi
case_ "--once: red at the read is red (no baseline)" 3 "red OPEN, MERGEABLE, 2 checks, 2 not finished green, red: codeql (optional), pending: ci (required)" --once <<'EOF'
S OPEN
M MERGEABLE
C pending required ci
C red optional codeql
EOF
case_ "--once: every check finished green" 4 "green OPEN, MERGEABLE, 1 checks, 0 not finished green" --once <<'EOF'
S OPEN
M MERGEABLE
C ok required ci
EOF
case_ "--once: no checks counts as green" 4 "green OPEN, MERGEABLE, 0 checks" --once <<'EOF'
S OPEN
M MERGEABLE
EOF
case_ "--once: conflict" 2 "conflict OPEN, CONFLICTING" --once <<'EOF'
S OPEN
M CONFLICTING
C ok required ci
EOF
case_ "--once: merged, no event written" 0 "merged MERGED" --once <<'EOF'
S MERGED
M UNKNOWN
EOF
event_ "--once writes no event" ""
case_ "--once: closed" 1 "closed CLOSED" --once <<'EOF'
S CLOSED
M UNKNOWN
EOF
PR_WATCH_RETRY=0 case_ "--once: a failed read is retried" 4 "green OPEN" --once <<'EOF'
FAIL
--
S OPEN
M MERGEABLE
C ok required ci
EOF
PR_WATCH_RETRY=0 case_ "--once: three failed reads are an error" 6 "error could not read the pull request 3 times" --once <<'EOF'
FAIL
EOF
rm -f "$tmp/i"; printf 'S OPEN\nM MERGEABLE\n' >"$tmp/reads"
out=$(PATH="$tmp/bin:$PATH" PRW_DIR=$tmp PRW_READS=$tmp/reads "$here/pr-watch.sh" --once 7 -R o/r 2>&1); got=$?
if [ "$got" = 4 ] && grep -qF "o/r#7 green" <<<"$out"; then pass=$((pass + 1)); echo "ok    --once N -R REPO: options after the number"
else fail=$((fail + 1)); echo "FAIL  --once N -R REPO: exit $got: $out"; fi
out=$("$here/pr-watch.sh" --once 7 8 2>&1); got=$?
if [ "$got" = 64 ]; then pass=$((pass + 1)); echo "ok    two numbers is a usage error"
else fail=$((fail + 1)); echo "FAIL  two numbers: exit $got"; fi
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
