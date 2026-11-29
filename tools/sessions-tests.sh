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

# The driver's first prompt names an absolute path.
fn=$(grep '^first_extra()' "$HERE/sessions.sh")
out=$(HANDBOOK=/h/book bash -c "$fn; first_extra driver")
case $out in *" /h/book/tools/state.sh watch "*) r=0 ;; *) r=1 ;; esac
ok "the driver's first prompt names the handbook's absolute state.sh" $r
out=$(HANDBOOK=/h/book bash -c "$fn; first_extra worker")
[ -z "$out" ]; ok "a worker's first prompt adds nothing" $?

echo "$fail failed"; [ "$fail" = 0 ]
