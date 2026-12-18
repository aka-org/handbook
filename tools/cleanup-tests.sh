#!/bin/bash
# tools/cleanup-tests.sh -- checks of tools/cleanup.sh against a scratch origin.
# Reads: cleanup.sh. Writes: a scratch directory under $TMPDIR, removed at the end.
HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
fail=0
ok() { if [ "$2" = 0 ]; then echo "ok    $1"; else echo "FAIL  $1"; fail=$((fail+1)); fi; }
g() { git -c user.email=a@b -c user.name=x "$@"; }

git init -q --bare -b main "$T/origin.git"
g clone -q "$T/origin.git" "$T/repo" 2>/dev/null
g -C "$T/repo" checkout -q -b main
seq 1 10 > "$T/repo/a"; g -C "$T/repo" add a; g -C "$T/repo" commit -qm base; g -C "$T/repo" push -q origin main
g clone -q "$T/origin.git" "$T/other" 2>/dev/null

# A branch's change to line 5; main then changes line 2 (in the patch's context)
# and takes the branch's change by rebase: `git cherry` no longer matches it.
mkwt() {  # NAME LINE TEXT: a worktree ../repo-NAME on branch NAME with one commit
  g -C "$T/repo" worktree add -q -b "$1" "$T/repo-$1" origin/main 2>/dev/null
  sed -i "$2s/.*/$3/" "$T/repo-$1/a"; g -C "$T/repo-$1" commit -qam "$1"
}
mkwt topic 5 five
g -C "$T/other" pull -q origin main; sed -i '2s/.*/two/' "$T/other/a"; g -C "$T/other" commit -qam ctx
g -C "$T/other" fetch -q "$T/repo" topic && g -C "$T/other" cherry-pick FETCH_HEAD >/dev/null && g -C "$T/other" push -q origin main
g -C "$T/repo" fetch -q origin
[ "$(git -C "$T/repo" cherry origin/main topic | grep -c '^+')" = 1 ]; ok "the setup: git cherry misses the rebased commit" $?
out=$(cd "$T/repo" && "$HERE/cleanup.sh" ../repo-topic topic 2>&1); rc=$?
[ $rc = 0 ] && grep -q 'only in context' <<<"$out" && tail -1 <<<"$out" | grep -qx 'cleaned up'
ok "a branch merged with only its context changed is cleaned up (R-monitor's case)" $?

# Shipped, then main changes the same line again: still shipped.
mkwt later 7 seven
g -C "$T/other" pull -q origin main; sed -i '4s/.*/four/' "$T/other/a"; g -C "$T/other" commit -qam ctx2
g -C "$T/other" fetch -q "$T/repo" later && g -C "$T/other" cherry-pick FETCH_HEAD >/dev/null
sed -i '7s/.*/SEVEN/' "$T/other/a"; g -C "$T/other" commit -qam after; g -C "$T/other" push -q origin main
out=$(cd "$T/repo" && "$HERE/cleanup.sh" ../repo-later later 2>&1); rc=$?
[ $rc = 0 ]; ok "a branch whose file main changed again after the merge is cleaned up" $?

# Not shipped: refused, nothing removed.
mkwt open 9 nine
out=$(cd "$T/repo" && "$HERE/cleanup.sh" ../repo-open open 2>&1); rc=$?
[ $rc = 1 ] && grep -q "refused: open has 1 commit(s) not on origin/main; its files not there as it has them: a" <<<"$out" \
  && [ -d "$T/repo-open" ] && git -C "$T/repo" rev-parse -q --verify refs/heads/open >/dev/null
ok "an unshipped branch is refused and kept" $?

# A branch that deletes a file main still has: refused.
g -C "$T/repo" worktree add -q -b del "$T/repo-del" origin/main 2>/dev/null
g -C "$T/repo-del" rm -q a; g -C "$T/repo-del" commit -qm del
out=$(cd "$T/repo" && "$HERE/cleanup.sh" ../repo-del del 2>&1); rc=$?
[ $rc = 1 ]; ok "a branch's deletion main does not have is refused" $?

echo "$fail failed"; [ "$fail" = 0 ]
