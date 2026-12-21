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
# is no longer live is dropped; `claim --wait` goes through after a release;
# `status` stamps Updated (keeping or replacing the rest of its line), sets or
# inserts Waits on:, appends to a section's end or a new section, adds the
# usage figures, writes another notes/ file with --file and refuses one
# outside notes/ or a missing file.
# Prints one line per case and exits 1 if any fails.
#
# Writes only under a mktemp directory, removed at exit. Needs util-linux flock.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export AKA_CONFIG=$T/none.env STATE_DIR=$T/state STATE_LIVE_CMD=true
# A handoff marks the caller's tmux window: never the real one of the session
# running these tests (it turned red, its log line in the scratch STATE_DIR).
unset TMUX_PANE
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
S --as driver event handoff "R-patch's done; R-weather next"
S wait done R-patch -w 2 >/dev/null; rc=$?; [ $rc = 75 ]; check "wait skips a line of another kind that names the pattern (exit $rc)" $?
S --as driver event note "R-x: done reading, R-patch next"
S wait done -w 2 >/dev/null; rc=$?; [ $rc = 75 ]; check "wait reads the kind column, not the detail (exit $rc)" $?
S --as R-patch event done 'unit 2 checked'
out=$(S wait done R-patch -w 3); rc=$?
[ $rc = 0 ] && grep -q ' R-patch done unit 2 checked$' <<<"$out"; check "wait matches the session column" $?
( sleep 1; S --as a event note 'saw a clash earlier'; sleep 0.5; S --as a event clash 'web vs b' ) & out=$(S watch -w 10 clash); rc=$?; wait
[ $rc = 0 ] && grep -q ' a clash web vs b$' <<<"$out"; check "watch reads the kind column, not the detail" $?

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
( sleep 1; S --as a event release-out ignored; sleep 0.5; S --as a event clash 'web vs b' ) & out=$(S watch -w 10); rc=$?; wait
[ $rc = 0 ] && grep -q ' a clash web vs b$' <<<"$out"; check "watch wakes on the next default-kind event, not a release-out" $?
( sleep 1; S --as a event note 'R: waits on the driver' ) & out=$(S watch -w 10); rc=$?; wait
[ $rc = 0 ] && grep -q ' a note R: waits on the driver$' <<<"$out"; check "watch wakes on a note by default (a session waits on the driver)" $?
for k in pr-merged ci-red; do
  ( sleep 1; S --as a event "$k" 'aka-org/x#7 y' ) & out=$(S watch -w 10); rc=$?; wait
  [ $rc = 0 ] && grep -q " a $k aka-org/x#7 y$" <<<"$out"; check "watch wakes on $k by default (pr-watch.sh writes it)" $?
done
( sleep 1; S --as a event note 'n1' ) & out=$(S watch -w 10 note); rc=$?; wait
[ $rc = 0 ] && grep -q ' note n1$' <<<"$out"; check "watch takes the kinds to wait for" $?

( sleep 1; S --as a event release-out 'v1'; sleep 0.5; S --as a event handoff 'R: unit 1 done' ) & out=$(S watch -w 10); rc=$?; wait
[ $rc = 0 ] && grep -q ' a handoff R: unit 1 done$' <<<"$out"; check "watch's default kinds skip release-out" $?
for k in stop "done"; do
  ( sleep 1; S --as a event "$k" 'R: waits on the merge' ) & out=$(S watch -w 10); rc=$?; wait
  [ $rc = 0 ] && grep -q " a $k R: waits on the merge$" <<<"$out"; check "watch wakes on $k by default (a session's end wakes the driver)" $?
done
S --as d claim web/x >/dev/null; S --as d event "done" 'all units merged'
S claims | grep -q '^d	'; [ $? = 1 ]; check "a done event drops the session's claims, as stop does" $?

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
out=$(cd "$R" && S slot run heavy -- bash sub/new.sh 2>&1); [ "$out" = new ]; check "a new worktree script run as bash PATH runs in the slot" $?
err=$(cd "$R" && S slot run heavy -- sub/new.sh 2>&1 >/dev/null); grep -qF 'state.sh slot run heavy -- bash sub/new.sh' <<<"$err"; check "the refusal names the in-slot form for a new script" $?
err=$(cd "$R" && S slot run heavy -- ./job.sh 2>&1 >/dev/null); grep -qF 'state.sh slot run heavy -- bash ./job.sh' <<<"$err"; check "the refusal names the in-slot form for a changed script" $?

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

# status
P=$T/repos/t; mkdir -p "$P/notes/status"; export REPOS_DIR=$T/repos
F=$P/notes/status/s1.md
cat > "$F" <<'EOF'
# Status: s1

Brief: b · worktree: w · branch: s1
Updated: 2026-01-01 10:00 EET (old note)

Waits on: nothing

## Done
- a
  - a's detail

## Usage

## Waiting on the user

## Next
- n
EOF
cp "$F" "$T/s1.orig"
now=$(date '+%F %R %Z')
S --as s1 status >/dev/null; rc=$?
[ $rc = 0 ] && grep -qx "Updated: $now (old note)" "$F"; check "status stamps Updated, keeping the rest of the line" $?
S --as s1 status -m "unit 2 done" --waits "the owner" >/dev/null
grep -qx "Updated: $now (unit 2 done)" "$F" && grep -qx "Waits on: the owner" "$F" && [ "$(grep -c '^Waits on:' "$F")" = 1 ]
check "status -m replaces the note; --waits sets the one Waits on: line" $?
S --as s1 status --add Done "b, commit 123" --add "Waiting on the user" "1. pick one" --add Next "m" >/dev/null
d=$(sed -n '/^## Done/,/^## Usage/p' "$F")
[ "$d" = "$(printf '## Done\n- a\n  - a'"'"'s detail\n- b, commit 123\n\n## Usage')" ]; check "status --add appends at the section's end, before its blank line" $?
sed -n '/^## Waiting on the user/,/^## Next/p' "$F" | grep -qx -- '- 1. pick one' && [ "$(tail -2 "$F")" = "$(printf -- '- n\n- m')" ]
check "status --add on an empty section and on the last one" $?
S --as s1 status --add PRs "#3 x -- open" >/dev/null
[ "$(tail -3 "$F")" = "$(printf '\n## PRs\n- #3 x -- open')" ]; check "status --add makes a missing section at the end" $?
cat > "$T/usage" <<'EOF'
#!/bin/bash
case " $* " in
  *" --flow "*) echo "s1: flow: 1 start(s), 9 calls, max 50k" ;;
  *) printf 'SESSION FRESH-IN CACHE-WRITE CACHE-READ OUTPUT TURNS\ns1 (ab) 1 2 3 4 5\ns1 (cd) 1 2 3 4 5\ntotal 2 4 6 8 10\n' ;;
esac
EOF
chmod +x "$T/usage"
STATE_USAGE_CMD=$T/usage S --as s1 status --usage >/dev/null
sed -n '/^## Usage/,/^## Waiting/p' "$F" | grep -qx -- "- $now: s1 (total) 2 fresh, 4 cache-write, 6 cache-read, 8 output, 10 turns; flow: 1 start(s), 9 calls, max 50k"
check "status --usage adds the total and the flow line to ## Usage" $?
printf '# Your list\n\nUpdated: 2026-01-01 10:00 EET. Only what waits on you.\n\n1. x\n' > "$P/notes/owner_list.md"
S --as driver status --file "$P/notes/owner_list.md" >/dev/null
grep -qx "Updated: $now. Only what waits on you." "$P/notes/owner_list.md"; check "status --file stamps another notes/ file" $?
printf 'Updated: x\n' > "$T/outside.md"; cp "$T/outside.md" "$T/outside.orig"
S --as driver status --file "$T/outside.md" 2>/dev/null; rc=$?
[ $rc = 2 ] && cmp -s "$T/outside.md" "$T/outside.orig"; check "status --file outside notes/ is refused, the file unchanged (exit $rc)" $?
S --as nobody status 2>/dev/null; rc=$?; [ $rc = 2 ]; check "status with no status file exits 2" $?
cp "$T/s1.orig" "$F"; sed -i '/^Waits on:/d' "$F"
S --as s1 status --waits "job x" >/dev/null
[ "$(sed -n '/^Updated:/{n;n;p}' "$F")" = "Waits on: job x" ]; check "status --waits inserts the line after Updated: when there is none" $?

# a handoff's red tab mark: only when no other session's watch runs
printf '#!/bin/sh\necho "$1" >> "%s"\n' "$T/marks" > "$T/mark.sh"; chmod +x "$T/mark.sh"
M() { TMUX_PANE=%9 STATE_TMUX_MARK=$T/mark.sh S "$@"; }
rm -f "$T/marks"; M --as a event handoff 'x'
[ "$(cat "$T/marks" 2>/dev/null)" = on ]; check "a handoff with no watch running marks the window" $?
rm -f "$T/marks"; S --as a event handoff 'x'
[ ! -e "$T/marks" ]; check "a handoff outside tmux marks nothing" $?
S --as drv watch -w 20 >/dev/null & wp=$!; sleep 1
[ -f "$D/watch.drv.pid" ]; check "a running watch keeps its pid file" $?
rm -f "$T/marks"; M --as a event handoff 'x'
[ ! -e "$T/marks" ]; check "a handoff while another session's watch runs leaves the tab alone" $?
wait $wp
[ ! -e "$D/watch.drv.pid" ]; check "the watch removes its pid file when it ends" $?
echo 99999999 > "$D/watch.old.pid"; rm -f "$T/marks"; M --as a event handoff 'x'
[ "$(cat "$T/marks" 2>/dev/null)" = on ]; check "a stale pid file (its process gone) does not count" $?
rm -f "$D/watch.old.pid"
S --as a watch -w 20 >/dev/null & wp=$!; sleep 1
rm -f "$T/marks"; M --as a event handoff 'x'
[ "$(cat "$T/marks" 2>/dev/null)" = on ]; check "the session's own watch does not count" $?
wait $wp
exit $fail
