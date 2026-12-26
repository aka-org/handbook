#!/bin/bash
# tools/wait-tests.sh -- runs tools/wait.sh against stand-ins for kubectl,
# gcloud and pr-watch.sh, in a scratch REPOS_DIR with one project and one
# status file, and checks each case's exit code, last line and the status
# file's `Waits on:` line during and after the wait. Needs no cluster, no
# Cloud Build and no GitHub. Exit 0 when every case holds.
set -u
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/repos/proj/notes/status" "$tmp/repos/proj/ops"
printf 'PROD_CONTEXT=ctx-a\nPROD_NAMESPACE=ns-a\nBUILD_PROJECT=bp\nPROD_REGION=r1\n' >"$tmp/repos/proj/ops/project.env"
status=$tmp/repos/proj/notes/status/s.md
# Each stand-in logs its arguments, copies the status file as it stands
# (the "during" view), and prints the next of its prepared reads ($W_READS,
# one per line; FAIL fails the read; the last read repeats).
cat >"$tmp/bin/stand" <<'EOF'
#!/bin/bash
echo "$*" >>"$W_DIR/args"; cp "$W_STATUS" "$W_DIR/during" 2>/dev/null
i=$(cat "$W_DIR/i" 2>/dev/null || echo 0); echo $((i + 1)) >"$W_DIR/i"
r=$(sed -n "$((i + 1))p" "$W_READS"); [ -n "$r" ] || r=$(tail -n1 "$W_READS")
[ "$r" != FAIL ] || exit 1
printf '%s\n' "${r//\\t/$'\t'}"
EOF
# The pr-watch.sh stand-in prints its reads as lines; a line "exit N" ends it.
cat >"$tmp/bin/prw" <<'EOF'
#!/bin/bash
echo "$*" >>"$W_DIR/args"
while IFS= read -r l; do
  case "$l" in "exit "*) exit "${l#exit }" ;; esac
  echo "$l"; cp "$W_STATUS" "$W_DIR/during.$(wc -l <"$W_DIR/args")"; sleep 0.1; cp "$W_STATUS" "$W_DIR/during"
done <"$W_READS"
EOF
chmod +x "$tmp/bin/stand" "$tmp/bin/prw"
pass=0; fail=0
ok() { pass=$((pass + 1)); echo "ok    $1"; }
bad() { fail=$((fail + 1)); echo "FAIL  $1"; }
fresh_status() {
  printf '# Status: s\n\nBrief: b.md · worktree: ../x-s · branch: s\nUpdated: 2026-01-01 10:00 EET\n\n%s\n## Done\n- a\n' "${1-Waits on: the owner}" >"$status"
}
# case_ NAME EXPECTED_EXIT EXPECTED_WORDS ARGS... -- reads on stdin
case_() {
  local name=$1 want=$2 words=$3; shift 3
  rm -f "$tmp/i" "$tmp/args" "$tmp/during"*; cat >"$tmp/reads"
  out=$(REPOS_DIR=$tmp/repos AKA_CONFIG=/dev/null TMUX_PANE='' STATE_SESSION='' W_DIR=$tmp W_READS=$tmp/reads \
    W_STATUS=$status WAIT_KUBECTL=$tmp/bin/stand WAIT_GCLOUD=$tmp/bin/stand WAIT_PR_WATCH=$tmp/bin/prw \
    "$here/wait.sh" --as s -p proj -i 0 "$@" 2>&1)
  got=$?; last=$(tail -n1 <<<"$out")
  if [ "$got" = "$want" ] && grep -qF -- "$words" <<<"$last"; then ok "$name (exit $got)"
  else bad "$name: exit $got, want $want; last line: $last"; fi
}
# file_ NAME FILE WORDS: FILE holds WORDS
file_() { if grep -qF -- "$3" "$2" 2>/dev/null; then ok "$1"; else bad "$1: no '$3' in $2: $(grep -h '^Waits on\|^Updated' "$2" 2>/dev/null | paste -sd'|')"; fi; }
nfile_() { if ! grep -qF -- "$3" "$2" 2>/dev/null; then ok "$1"; else bad "$1: '$3' still in $2"; fi; }

fresh_status
case_ "job: active, then complete" 0 "job sync-1 complete" job sync-1 <<'EOF'
|1
Complete=True |
EOF
file_ "job: during the wait, Waits on: names the job and the command" "$tmp/during" "Waits on: job sync-1 in ns-a on ctx-a (wait.sh --as s -p proj job sync-1), since"
file_ "job: the project's context and namespace are passed" "$tmp/args" "--context ctx-a -n ns-a get job sync-1"
file_ "job: at the end, Waits on: nothing with the last line" "$status" "Waits on: nothing (last wait: job sync-1 complete)"
nfile_ "job: Updated: was stamped" "$status" "Updated: 2026-01-01 10:00 EET"
file_ "job: the rest of the file is kept" "$status" "## Done"

fresh_status
case_ "job: failed" 3 "job j failed" job j --context c2 -n n2 <<'EOF'
Failed=True |
EOF
file_ "job: flags win over project.env" "$tmp/args" "--context c2 -n n2 get job j"

fresh_status
case_ "job: five failed reads (or no such job)" 6 "error" job nope <<'EOF'
FAIL
EOF

# --cron: the reads are the CronJob (suspend|schedule), its Jobs as "NAME
# OWNER [manual];" and then the Job found.
fresh_status
case_ "job --cron: the next Job of the CronJob is found and waited on" 0 "job c-3 complete" job --cron c <<'EOF'
false|45 * * * *
c-1 CronJob/c ;c-2 CronJob/c ;
c-1 CronJob/c ;c-2 CronJob/c ;d-9 CronJob/d ;hand / ;c-hand CronJob/c manual;
FAIL
c-2 CronJob/c ;c-hand CronJob/c manual;c-3 CronJob/c ;c-4 CronJob/c ;
|1
Complete=True |
EOF
file_ "job --cron: the start line names the schedule and the last Job" <(echo "$out") "cronjob c watching: its next Job, schedule 45 * * * * (last: c-2)"
file_ "job --cron: during, Waits on: names the CronJob, the command and the Job" "$tmp/during" "Waits on: cronjob c in ns-a on ctx-a (wait.sh --as s -p proj job --cron c), since"
file_ "job --cron: during the Job, Waits on: says which it is" "$tmp/during" "; started as c-3"
file_ "job --cron: the Job found is read, not the CronJob" "$tmp/args" "-n ns-a get job c-3"
file_ "job --cron: at the end, Waits on: nothing" "$status" "Waits on: nothing (last wait: job c-3 complete)"

fresh_status
case_ "job --cron: no Job there yet, and the first one fails" 3 "job c-1 failed" job --cron c <<'EOF'
false|45 * * * *
;
c-1 CronJob/c ;
Failed=True |
EOF

fresh_status
case_ "job --cron: a suspended CronJob is an error" 6 "cronjob c error it is suspended" job --cron c <<'EOF'
true|45 * * * *
c-1 CronJob/c ;
EOF

fresh_status
case_ "job --cron: no such CronJob" 6 "cronjob nope error" job --cron nope <<'EOF'
FAIL
EOF
case_ "a bad call: a job's name and --cron" 64 "not both" job c-1 --cron c <<'EOF'
EOF

fresh_status
case_ "build: pending approval, working, then success" 0 "build b1 success" build b1 <<'EOF'
PENDING\tPENDING
WORKING\tAPPROVED
SUCCESS\tAPPROVED
EOF
file_ "build: the start line says it waits on the approval" <(echo "$out") "watching: PENDING, approval PENDING"
file_ "build: project and region from project.env" "$tmp/args" "--project bp --region r1"
file_ "build: at the end, Waits on: nothing" "$status" "Waits on: nothing (last wait: build b1 success)"

fresh_status
case_ "build: rejected approval ends as cancelled" 3 "build b2 cancelled (approval REJECTED)" build b2 <<'EOF'
CANCELLED\tREJECTED
EOF

fresh_status ""
case_ "no Waits on: line: one is added after Updated:" 0 "complete" job k <<'EOF'
Complete=True |
EOF
file_ "no Waits on: line: the line exists after the wait" "$status" "Waits on: nothing (last wait: job k complete)"

fresh_status
case_ "pr: green ends the wait without --until" 4 "#7 green" pr -R o/r 7 <<'EOF'
2026-01-01 10:00 EET o/r#7 watching: OPEN, MERGEABLE, 1 checks, 1 not finished green
2026-01-01 10:01 EET o/r#7 green all 1 checks finished without a failure
exit 4
EOF
file_ "pr: pr-watch.sh gets -R and the number, no -u" "$tmp/args" "-i 0 -t 8 -R o/r 7"
file_ "pr: during, Waits on: names the checks" "$tmp/during.1" "Waits on: the checks of o/r#7 (wait.sh --as s -p proj pr -R o/r 7)"
file_ "pr: at the end, the green line is in Waits on:" "$status" "Waits on: nothing (last wait: o/r#7 green all 1 checks"

fresh_status
case_ "pr --until merged: green written, merge ends it" 0 "#7 merged" pr -R o/r 7 --until merged <<'EOF'
2026-01-01 10:00 EET o/r#7 watching: OPEN, MERGEABLE, 1 checks, 1 not finished green
2026-01-01 10:01 EET o/r#7 green (waiting for the merge) all 1 checks finished without a failure
2026-01-01 10:05 EET o/r#7 merged
exit 0
EOF
file_ "pr --until merged: pr-watch.sh gets -u" "$tmp/args" "-R o/r -u 7"
file_ "pr --until merged: during, Waits on: names the merge" "$tmp/during.1" "Waits on: the merge of o/r#7"
file_ "pr --until merged: after the green line, Waits on: says green" "$tmp/during" "checks green at"
file_ "pr --until merged: at the end, Waits on: nothing" "$status" "Waits on: nothing (last wait: o/r#7 merged"

case_ "a bad call: pr without a number" 64 "number" pr <<'EOF'
EOF
rm -f "$status"
case_ "no status file: the wait still runs" 0 "complete" job k <<'EOF'
Complete=True |
EOF
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
