# Git, pull requests and releases

## Commits

- **A commit subject** is `area: what changed` -- imperative, 72 characters
  at most, one change (`web: draw win-rate noise as a band`, `reports: drop
  the weekly's Singles section`). The detail and the why go in the body,
  wrapped at 72.
- **The commit check** runs before every session's `git commit` in every
  repository (`tools/commit-check.py`, a hook of the user-level settings;
  a repository may add its own beside it, in its `.claude/settings.json`).
  Its messages say what to fix and where the rule is; a blocked commit is
  fixed, never forced past the check.

## Pull requests

- **A pull request carries the finished solution, not its history**:
  before it opens, the branch is tidied into a few commits -- code (split by
  area when large), checks and scripts, docs and the changelog, the release
  commit last when it ships. No fix-up, revert or retry commits.
- **One pull request per piece of work.** Everything going out in the same
  release goes on one branch, one commit per area, one pull request. Split
  only for a real reason: a different repository, a change that must wait
  for a later release, or a separate line of work with its own review. Work
  that waits on something goes on a second branch with no pull request
  until it is ready. Before opening one, check whether an open pull request
  of the session should take the commit instead.
- **A pull request's title** says what it delivers, 70 characters at most,
  with `(X.Y.Z)` at the end when it releases; its body is short lists under
  Summary, Changes, Checked and Deploy notes.
- **Pushing and opening**: every session -- a worker too -- pushes its own
  work branch (`git push`) and opens its pull request with the push tool
  (`PUSH_TOOL` in the workstation config, today
  `~/repos/gcp-infra/tools/ghpr`): `open DIR --title ... --body-file ...`
  (git over SSH with the workstation's key); the owner reviews and merges.
  Merging, pushing a default branch and tags stay the owner's, and no
  role's rules allow them. Creating cloud resources, anything that costs money, and
  applying infrastructure still need asking first.
- **Force-pushing** only as `--force-with-lease`, only to the session's own
  pull request branch before it is merged -- to fold a review fix into the
  commit it belongs to. Never to `main`, never after a merge.
- **Stacked pull requests**: the repositories merge by rebase, which
  rewrites the commits, so a pull request stacked on a merged one shows
  conflicts. Prefer independent pull requests off `main`; when stacking is
  needed, say so in the body, and after each merge rebase the next one
  (`git rebase --onto origin/main <old base tip>`), push with
  `--force-with-lease`, wait for CI, then say it's mergeable.

## Releases

A pull request meant to reach production on its own carries its release:
its last commit renames `CHANGELOG.md`'s `## Unreleased` to the next
`## X.Y.Z` (subject `Release X.Y.Z`), so merging it is the release. A
separate release pull request only when several merged pull requests are
to ship together.

## Branches and worktrees

Each piece of work runs in a worktree of its own (`../<repo>-<x>`), on a
branch named after the work, created from `main`; a repository's main
checkout stays on `main` (deploy tooling and imports read it). Another
session's worktree or branch is never committed to, checked out, rebased,
pushed or removed. A worktree is removed once its branch has shipped.

## Dependencies

Before adding a dependency, look up its current release on the registry
(`npm view <pkg> version time`, `pip index versions <pkg>`) and pin that;
benchmarks and checks run on that version. A version held back on purpose
gets a Dependabot ignore rule with a comment saying why and when it lifts.

## Ignore patterns

A bare directory name in `.gitignore` (`data/`, no leading slash) matches
that name at every depth. In a repository with two directories of one name
that differ in purpose (a regenerated `data/` and a hand-written
`engine/data/`), the pattern silently excludes the tracked one, which then
sits uncommitted and unbacked-up. Anchor a pattern meant for one place
(`/data/`), and when a name repeats check `git ls-files <dir>` and
`git check-ignore -v` for each directory of that name.
