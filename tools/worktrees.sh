#!/bin/bash
# tools/worktrees.sh [--apply] [REPO_DIR]
#
# Lists every worktree of a repository (REPO_DIR, any checkout or worktree
# of it; default the current directory's) except the main checkout, one
# line each: its directory, its branch, how many files are uncommitted
# (untracked ones included, ignored ones not), how many of its commits are
# unshipped, whether its branch is on GitHub, its pull request and state,
# and which session's status file (`notes/status/*.md` in the main
# checkout) names it. Then the verdict:
#
#   remove  clean, shipped, named by no status file
#   keep    anything else, with the reason
#
# "Shipped" means `git cherry main <branch>` lists no commit missing from
# `main`: every commit's change is already there, which is what a rebase
# merge leaves (the commits on main are new ones with the same patches).
# A worktree with no commits of its own and nothing uncommitted counts as
# shipped too: removing it loses nothing. It is read against the local
# `main`, so pull the main checkout first; a stale `main` only makes a
# shipped worktree look unshipped, never the reverse.
#
# A `.venv` symlink (a worktree's link to the main checkout's virtualenv)
# is not counted as uncommitted: a branch older than `.gitignore`'s `.venv`
# line sees it as untracked. --apply deletes the link alone, never the
# virtualenv it points to, before removing the worktree.
#
# --apply removes each "remove" worktree (`git worktree remove`, which
# itself refuses a worktree with changes) and deletes its local branch.
# Without it nothing changes. The branch on GitHub is left alone. A
# worktree with uncommitted files or unshipped commits, or one a status
# file names (a running session's), is never removed.
#
# Written for the aka-org repositories: the base branch is `main`. A
# project's `ops/worktrees.sh` calls this with its own directory.
#
# Reads: the main checkout's worktree list and branches, `git ls-remote`
# of origin (over the GitHub SSH key, named in ~/.ssh/config), `gh pr list`, notes/status/*.md.
set -u
APPLY=false
[ "${1:-}" = "--apply" ] && { APPLY=true; shift; }
ROOT=$(cd "${1:-.}" && pwd) || exit 2
git -C "$ROOT" rev-parse --git-dir >/dev/null 2>&1 || { echo "$ROOT is not a git repository" >&2; exit 2; }
MAIN=$(dirname "$(git -C "$ROOT" rev-parse --path-format=absolute --git-common-dir)")
STATUS_DIR="$MAIN/notes/status"

remote_heads=$(git -C "$MAIN" ls-remote --heads origin 2>/dev/null | sed 's#.*refs/heads/##')
prs=$(cd "$MAIN" && gh pr list --state all --limit 500 --json headRefName,number,state \
  -q '.[] | "\(.headRefName) #\(.number) \(.state)"' 2>/dev/null)

printf '%-28s %-26s %5s %5s %-6s %-16s %-10s %s\n' WORKTREE BRANCH DIRTY AHEAD REMOTE PR STATUS VERDICT
to_remove=()
while read -r path; do
  [ "$path" = "$MAIN" ] && continue
  name=$(basename "$path")
  if [ ! -d "$path" ]; then
    printf '%-28s %s\n' "$name" "(directory gone: git worktree prune)"
    continue
  fi
  branch=$(git -C "$path" symbolic-ref --short -q HEAD || echo "(detached)")
  ref=$([ "$branch" = "(detached)" ] && echo HEAD || echo "$branch")
  dirty=$(git -C "$path" status --porcelain 2>/dev/null \
    | { if [ -L "$path/.venv" ]; then grep -vx '?? .venv'; else cat; fi; } | wc -l)
  ahead=$(git -C "$path" cherry main "$ref" 2>/dev/null | grep -c '^+')
  remote=$(echo "$remote_heads" | grep -qx "$branch" && echo yes || echo no)
  pr=$(echo "$prs" | awk -v b="$branch" '$1 == b { print $2, $3; exit }')
  named=""
  if [ -d "$STATUS_DIR" ]; then
    named=$(grep -lwF -e "$name" -e "$branch" "$STATUS_DIR"/*.md 2>/dev/null \
      | xargs -r -n1 basename | sed 's/\.md$//' | paste -sd, -)
  fi
  reasons=()
  [ "$dirty" -gt 0 ] && reasons+=("uncommitted")
  [ "$ahead" -gt 0 ] && reasons+=("unshipped")
  [ -n "$named" ] && reasons+=("named by $named")
  if [ ${#reasons[@]} -eq 0 ]; then
    verdict=remove
    to_remove+=("$path|$branch")
  else
    verdict="keep: $(IFS=,; echo "${reasons[*]}")"
  fi
  printf '%-28s %-26s %5s %5s %-6s %-16s %-10s %s\n' "$name" "$branch" "$dirty" "$ahead" "$remote" "${pr:--}" "${named:--}" "$verdict"
done < <(git -C "$MAIN" worktree list --porcelain | sed -n 's/^worktree //p')

echo
echo "${#to_remove[@]} to remove."
$APPLY || { [ ${#to_remove[@]} -gt 0 ] && echo "Dry run: --apply removes them."; exit 0; }

for item in "${to_remove[@]}"; do
  path=${item%%|*}; branch=${item#*|}
  echo "== removing $path"
  [ -L "$path/.venv" ] && rm "$path/.venv"
  git -C "$MAIN" worktree remove "$path" || { echo "   left in place"; continue; }
  [ "$branch" != "(detached)" ] && git -C "$MAIN" branch -D "$branch"
done
