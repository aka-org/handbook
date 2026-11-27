#!/bin/bash
# tools/claude-settings-tests.sh
#
# Checks tools/claude-settings.sh end to end against throwaway files, never
# the real ~/.claude/settings.json: a scratch REPOS_DIR whose one project
# defines only some placeholders (so auto-mode lines are dropped) and a
# scratch user file (CLAUDE_SETTINGS). Cases:
#   1. the difference mode lists the dropped lines and exits 1;
#   2. the apply mode refuses while lines would be dropped (exit 3) and
#      leaves the user file byte for byte as it was;
#   3. with --allow-dropped it applies (exit 0), keeps the user's own keys,
#      and leaves a backup beside the file.
# Prints one line per case and exits 1 if any fails.
#
# Reads the handbook's claude/settings.json. Writes only under a mktemp
# directory, removed at exit. Needs jq and python3.
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/repos/p/ops"
echo 'PROD_PROJECT=example' > "$T/repos/p/ops/project.env"
echo '{"model": "mine", "statusLine": {"type": "command", "command": "old"}}' > "$T/user.json"
cp "$T/user.json" "$T/before.json"
run() { REPOS_DIR="$T/repos" CLAUDE_SETTINGS="$T/user.json" "$HERE/tools/claude-settings.sh" "$@"; }
fail=0
check() { if [ "$2" = 0 ]; then echo "ok    $1"; else echo "FAIL  $1"; fail=1; fi; }

out=$(run 2>&1); rc=$?
[ $rc = 1 ] && grep -q 'would be dropped' <<<"$out"; check "difference mode lists dropped lines (exit $rc)" $?

out=$(run --apply 2>&1); rc=$?
[ $rc = 3 ] && cmp -s "$T/user.json" "$T/before.json"; check "apply refuses while lines are dropped, file untouched (exit $rc)" $?

out=$(run --apply --allow-dropped 2>&1); rc=$?
[ $rc = 0 ] && [ "$(jq -r .model "$T/user.json")" = mine ] && [ "$(jq -r .statusLine.command "$T/user.json")" != old ] \
  && ls "$T"/user.json.bak-* >/dev/null 2>&1; check "apply --allow-dropped applies, keeps own keys, backs up (exit $rc)" $?
exit $fail
