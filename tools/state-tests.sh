#!/bin/bash
# tools/state-tests.sh
#
# Checks tools/state.sh against a scratch state directory (STATE_DIR in a
# mktemp directory, no real config read). Cases: a slot excludes a second
# holder and times out with 75; a holder killed with SIGKILL frees the slot
# at once; a command's orphaned child does not keep it; `slot who` names the
# holder; events append whole lines, reject an unknown kind and flatten
# newlines, survive 20 concurrent writers; `wait` finds an old event, times
# out, and wakes on a later one; `event --file` reads the detail from a file;
# `denied` logs a PermissionDenied hook's input, even unreadable input;
# `watch` waits for a new event of its kinds only; claims clash on the same path, on a parent
# or child path and on the same branch but not on a sibling path; a clash is
# logged; `release` and a `stop` event free claims; a claim of a session that
# is no longer live is dropped; `claim --wait` goes through after a release.
# Prints one line per case and exits 1 if any fails.
#
# Writes only under a mktemp directory, removed at exit. Needs util-linux flock.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export AKA_CONFIG=$T/none.env STATE_DIR=$T/state STATE_LIVE_CMD=true
S() { "$HERE/tools/state.sh" -p t "$@"; }
fail=0
check() { if [ "$2" = 0 ]; then echo "ok    $1"; else echo "FAIL  $1"; fail=1; fi; }
D=$STATE_DIR/t/coord

# slots
S --as a slot run heavy -- sleep 4 & sleep 0.5
S --as b slot run heavy -w 1 -- true; rc=$?
[ $rc = 75 ]; check "a held slot makes a second holder time out (exit $rc)" $?
S slot who heavy | grep -q 'held by a'; check "slot who names the holder" $?
wait
S slot who heavy | grep -q free; check "the slot is free after the holder exits" $?

S --as a slot run heavy -- sleep 6 & sleep 0.5
# Only this test's flock: the pattern carries the scratch path, never the
# machine's real slot (a bare "slots/heavy.lock" killed a live session's job).
h=$(pgrep -f "^flock .* $D/slots/heavy\.lock " | head -1)
if [ -n "$h" ]; then kill -9 "$h"; fi; sleep 0.3
s=$(date +%s%N); S --as b slot run heavy -w 5 -- true; rc=$?; e=$(( ($(date +%s%N)-s)/1000000 ))
[ $rc = 0 ] && [ $e -lt 1500 ]; check "a holder killed with SIGKILL frees the slot (next got it in $e ms)" $?

S --as a slot run heavy -- bash -c 'sleep 5 & exit 0'; sleep 0.3
s=$(date +%s%N); S --as b slot run heavy -w 5 -- true; rc=$?; e=$(( ($(date +%s%N)-s)/1000000 ))
[ $rc = 0 ] && [ $e -lt 1500 ]; check "an orphaned child does not keep the slot ($e ms)" $?

# events
S --as a event pr-merged '#12 done'; S --as a event note $'two\nlines'
[ "$(wc -l < "$D/events.log")" = 2 ] && grep -q ' a pr-merged #12 done$' "$D/events.log"; check "events are one line each" $?
S event bogus 2>/dev/null; rc=$?; [ $rc = 2 ]; check "an unknown kind is refused (exit $rc)" $?
: > "$D/events.log"
for i in $(seq 20); do S --as "w$i" event note "line $i with some padding to make it longer than a few bytes" & done; wait
[ "$(wc -l < "$D/events.log")" = 20 ] && [ "$(grep -c ' note line [0-9]* with some padding' "$D/events.log")" = 20 ]; check "20 concurrent writers keep 20 whole lines" $?

# wait
S --as a event release-out 0.11.0
out=$(S wait release-out 0.11.0 -w 3); rc=$?
[ $rc = 0 ] && grep -q 'release-out 0.11.0' <<<"$out"; check "wait finds an event already logged" $?
S wait pr-merged '#99' -w 2 >/dev/null; rc=$?; [ $rc = 75 ]; check "wait times out (exit $rc)" $?
( sleep 1.5; S --as a event pr-merged '#99 merged' ) & out=$(S wait pr-merged '#99' -w 10); rc=$?; wait
[ $rc = 0 ] && grep -q '#99 merged' <<<"$out"; check "wait wakes on a later event" $?

# event --file, denied, watch
printf 'ran x.sh --apply\nand push main' > "$T/detail"
S --as a event blocked-command --file "$T/detail"
tail -1 "$D/events.log" | grep -q ' a blocked-command ran x.sh --apply and push main$'; check "event --file reads the detail from the file, one line" $?
S event note --file "$T/missing" 2>/dev/null; rc=$?; [ $rc = 2 ]; check "event --file of a missing file is refused (exit $rc)" $?
printf '%s\n' '{"tool_name":"Bash","tool_input":{"command":"skaffold run\n  --tail"},"reason":"[Undermining Oversight]"}' | S --as h denied
tail -1 "$D/events.log" | grep -q ' h blocked-command Bash: skaffold run --tail -- \[Undermining Oversight\]$'; check "denied logs the hook's tool, command and reason" $?
echo 'not json' | S --as h denied; rc=$?
[ $rc = 0 ] && tail -1 "$D/events.log" | grep -q ' h blocked-command auto mode refused'; check "denied still logs on unreadable input, exit $rc" $?
S watch -w 2 >/dev/null; rc=$?; [ $rc = 75 ]; check "watch ignores events already logged and times out (exit $rc)" $?
( sleep 1; S --as a event note ignored; sleep 0.5; S --as a event clash 'web vs b' ) & out=$(S watch -w 10); rc=$?; wait
[ $rc = 0 ] && grep -q ' a clash web vs b$' <<<"$out"; check "watch wakes on the next default-kind event, not a note" $?
for k in pr-merged ci-red; do
  ( sleep 1; S --as a event "$k" 'aka-org/x#7 y' ) & out=$(S watch -w 10); rc=$?; wait
  [ $rc = 0 ] && grep -q " a $k aka-org/x#7 y$" <<<"$out"; check "watch wakes on $k by default (pr-watch.sh writes it)" $?
done
( sleep 1; S --as a event note 'n1' ) & out=$(S watch -w 10 note); rc=$?; wait
[ $rc = 0 ] && grep -q ' note n1$' <<<"$out"; check "watch takes the kinds to wait for" $?

( sleep 1; S --as a event note 'n2'; S --as a event stop 'x'; sleep 0.5; S --as a event handoff 'R: unit 1 done' ) & out=$(S watch -w 10); rc=$?; wait
[ $rc = 0 ] && grep -q ' a handoff R: unit 1 done$' <<<"$out"; check "watch's default kinds are blocked-command, clash and handoff (not stop)" $?

( sleep 1; S --as a event near-handoff 'context 121k' ) & out=$(S watch -w 10); rc=$?; wait
[ $rc = 0 ] && grep -q ' a near-handoff context 121k$' <<<"$out"; check "watch's default kinds include near-handoff" $?
( sleep 1; S --as w event stop 'mine'; sleep 0.5; S --as a event clash 'other' ) & out=$(S --as w watch -w 10 stop clash); rc=$?; wait
[ $rc = 0 ] && grep -q ' a clash other$' <<<"$out"; check "watch skips the watching session's own lines" $?

# a handoff warns when the status file is over 6 KB
HR=$T/hrepo; git init -q -b main "$HR"; mkdir -p "$HR/notes/status"
head -c 7000 /dev/zero | tr '\0' x > "$HR/notes/status/big.md"; echo small > "$HR/notes/status/small.md"
err=$(cd "$HR" && S --as big event handoff 'x' 2>&1 >/dev/null); grep -q 'status/big.md is 7 KB' <<<"$err"; check "a handoff with a status file over 6 KB warns" $?
err=$(cd "$HR" && S --as small event handoff 'x' 2>&1 >/dev/null); [ -z "$err" ]; check "a handoff with a short status file is quiet" $?
err=$(cd "$HR" && S --as none event handoff 'x' 2>&1 >/dev/null); [ -z "$err" ]; check "a handoff with no status file is quiet" $?

# a repository job runs only as on origin/main
R=$T/jobrepo; git init -q -b main "$R" && printf '#!/bin/sh\necho ran\n' > "$R/job.sh" && chmod +x "$R/job.sh"
git -C "$R" add job.sh && git -C "$R" -c user.email=t@t -c user.name=t commit -q -m j && git -C "$R" update-ref refs/remotes/origin/main HEAD
out=$(cd "$R" && S slot run heavy -- ./job.sh 2>&1); [ "$out" = ran ]; check "a repository job as on origin/main runs" $?
echo 'echo injected' >> "$R/job.sh"
(cd "$R" && S slot run heavy -- ./job.sh >/dev/null 2>&1); rc=$?; [ $rc = 2 ]; check "a job changed from origin/main is refused (exit $rc)" $?
mkdir -p "$R/sub" && printf '#!/bin/sh\necho new\n' > "$R/sub/new.sh" && chmod +x "$R/sub/new.sh"
(cd "$R" && S slot run heavy -- sub/new.sh >/dev/null 2>&1); rc=$?; [ $rc = 2 ]; check "an uncommitted repository job is refused (exit $rc)" $?
(cd "$R" && S slot run heavy -- bash job.sh >/dev/null 2>&1); rc=$?; [ $rc = 0 ]; check "a changed copy run as bash PATH goes through (exit $rc)" $?

# claims
cd "$T" && git init -q repo && cd repo || exit 1
S --as a claim --branch ba web/src docs/x.md >/dev/null; rc=$?; [ $rc = 0 ]; check "a claim is recorded" $?
S --as b claim --branch bb web/src/lib >/dev/null; rc=$?; [ $rc = 3 ]; check "a child path of a claimed path clashes (exit $rc)" $?
S --as b claim --branch bb web >/dev/null; rc=$?; [ $rc = 3 ]; check "a parent path clashes (exit $rc)" $?
S --as b claim --branch bb web/srcs docs/y.md >/dev/null; rc=$?; [ $rc = 0 ]; check "a sibling path with the same prefix does not clash (exit $rc)" $?
S --as c claim --branch ba other >/dev/null; rc=$?; [ $rc = 3 ]; check "the same branch clashes (exit $rc)" $?
grep -q ' c clash ' "$D/events.log"; check "a clash is logged" $?
S --as a release; S --as c claim --branch bc web/src >/dev/null; rc=$?; [ $rc = 0 ]; check "release frees the claims (exit $rc)" $?
S --as c event stop finished; S --as d claim --branch bd web/src >/dev/null; rc=$?; [ $rc = 0 ]; check "a stop event frees the session's claims (exit $rc)" $?
STATE_LIVE_CMD="echo e" S --as e claim --branch be z >/dev/null
STATE_LIVE_CMD="echo e" S --as e claims | grep -q $'^d\t'; rc=$?; [ $rc != 0 ]; check "a claim of a session that is not live is dropped" $?
S --as f claim --branch bf zz >/dev/null
( sleep 1.5; S --as f release ) & S --as g claim --wait -w 10 --branch bg zz >/dev/null; rc=$?; wait
[ $rc = 0 ]; check "claim --wait goes through after the release (exit $rc)" $?
exit $fail
