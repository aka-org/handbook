#!/bin/bash
# tools/cleanup.sh WORKTREE BRANCH...
#
# Removes a finished session's worktree and its local branch(es) in one
# command, so the owner approves one prompt that names everything. It is the
# only cleanup path: the role rules ask before this command and deny a bare
# `git worktree remove` and `git branch -d/-D`. Run from the repository's main
# checkout or any of its worktrees; WORKTREE is a directory (`../repo-name`).
# Its last line, "cleaned up", is printed only after `git worktree list` and
# the branch list are read again and no longer name them, so a status file
# can quote it as the check.
#
# It refuses, and removes nothing, when: WORKTREE is the main checkout or is
# not a worktree of this repository; it holds uncommitted files (untracked
# ones included; a `.venv` symlink is not counted); a BRANCH is the one
# checked out in the main checkout; or a BRANCH holds a commit that is neither
# on origin/main nor patch-equal to one there (`git cherry origin/main`), that
# is, work that has not shipped. A rebase merge leaves new commits with the
# same patches, which `git cherry` sees; `git branch -d` would not.
# A merged branch is deleted on GitHub by the repository itself: nothing is
# pushed. Prints each step. Exit 0 done, 1 refused.
set -u
[ $# -ge 2 ] || { sed -n 2,5p "$0" | sed 's/^# \{0,1\}//'; exit 2; }
wt=$1; shift
top=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "not in a repository" >&2; exit 1; }
main=$(git worktree list --porcelain | awk '/^worktree /{print $2; exit}')
wt=$(cd "$wt" 2>/dev/null && pwd -P) || { echo "refused: no such directory" >&2; exit 1; }
[ "$wt" != "$main" ] || { echo "refused: $wt is the main checkout" >&2; exit 1; }
git worktree list --porcelain | grep -qx "worktree $wt" || { echo "refused: $wt is not a worktree of $top" >&2; exit 1; }
dirty=$(git -C "$wt" status --porcelain | grep -v '^?? \.venv$')
[ -z "$dirty" ] || { echo "refused: uncommitted files in $wt:" >&2; echo "$dirty" | head -5 >&2; exit 1; }
git -C "$main" fetch -q origin 2>/dev/null
for b in "$@"; do
  git -C "$main" rev-parse -q --verify "refs/heads/$b" >/dev/null || { echo "refused: no local branch $b" >&2; exit 1; }
  [ "$(git -C "$main" symbolic-ref --short HEAD)" != "$b" ] || { echo "refused: $b is checked out in the main checkout" >&2; exit 1; }
  open=$(git -C "$main" cherry origin/main "$b" | grep -c '^+')
  [ "$open" = 0 ] || { echo "refused: $b has $open commit(s) not on origin/main" >&2; exit 1; }
done
rm -f "$wt/.venv" 2>/dev/null
git -C "$main" worktree remove "$wt" && echo "removed worktree $wt" || exit 1
for b in "$@"; do git -C "$main" branch -D "$b" >/dev/null && echo "deleted branch $b"; done
# Read the state again rather than trust the commands' exit codes.
left=""
git -C "$main" worktree list --porcelain | grep -qx "worktree $wt" && left="$left worktree $wt;"
for b in "$@"; do
  git -C "$main" rev-parse -q --verify "refs/heads/$b" >/dev/null && left="$left branch $b;"
done
[ -z "$left" ] || { echo "not cleaned up, still there:$left" >&2; exit 1; }
echo "cleaned up"
