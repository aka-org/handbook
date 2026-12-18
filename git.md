# Git, pull requests and releases

## Commits

- **Subject**: `area: what changed`. Imperative, at most 72 characters,
  one change. Examples: `web: draw win-rate noise as a band`,
  `reports: drop the weekly's Singles section`.
- **Body**: the detail and the why, wrapped at 72.
- **The commit check** runs before every `git commit` in every repository
  (`tools/commit-check.py`, a user-level hook). A repository may add its
  own beside it, in its `.claude/settings.json`.
  - Its messages say what to fix and where the rule is.
  - Fix a blocked commit; never force past the check.
- **A message that trips a role rule**: a deny rule matches the whole
  command's text, so a message naming a protected path or `push ... main`
  can be refused. Write the message to a file and commit with `-F`.

## Pull requests

- **Carry the finished solution, not its history.** Before opening, tidy
  the branch into a few commits:
  - code, split by area when large;
  - checks and scripts;
  - docs and the changelog;
  - the release commit last, when it ships.
  - No fix-up, revert or retry commits.
- **One pull request per piece of work.** What ships in one release goes
  on one branch, one commit per area.
  - Split only for a real reason: a different repository, a change that
    must wait for a later release, or a separate line of work with its
    own review.
  - Work that waits on something goes on a second branch with no pull
    request until it is ready.
  - Before opening one, check whether an open pull request of yours
    should take the commit instead.
- **One session, one branch.** A session's units that ship in the same
  window go on one branch and one pull request, a commit per unit. A fix
  to an open pull request goes onto its branch. A session never opens two
  pull requests that touch the same files (the changelog, say): they
  conflict, and the second costs a rebase round. Separate pull requests
  only for work that ships at different times. The pull request opens only
  when every unit of the brief that ships together is done and the owner has
  OK'd the whole of it running locally (each unit's own look stays); until
  then the branch may be pushed for safety but has no pull request. Across
  fresh restarts of the session the branch carries on and the pull request
  is the last unit's step. A release is cut only from such a finished one.
- **A move is its own commit.** Moving text or code and rewriting it are
  separate commits, so the rewrite reviews alone.
- **Title**: what it delivers, at most 70 characters, with `(X.Y.Z)` at
  the end when it releases.
- **Body**: short lists under Summary, Changes, Checked, Deploy notes.
  After review fixes, update the body to the final state; don't append.
- **Rebase onto `origin/main` before opening** (and again before saying a
  pull request is mergeable): other sessions' pull requests merge while
  you work. Resolve the conflicts on your branch, run the checks again;
  the owner never gets a pull request that conflicts with `main`. A
  `pr-merged` event (`state.sh tail`) says when `main` moved.
- **Read your own full diff** before saying a pull request is ready:
  unrelated changes, debug code, leftovers.
- **Review findings** are marked *blocking* or *non-blocking*, so the
  merge decision reads in one line.
- **Pushing and opening**: every session pushes its own branch (`git
  push`) and opens its pull request with the push tool (`PUSH_TOOL`,
  `open DIR --title ... --body-file ...`). The owner reviews and merges.
  `open` pushes with `--force-with-lease`, so a branch rebased onto
  `origin/main` goes up again without a separate force-push, and a branch
  someone else pushed to is refused.
- **Editing an open pull request's body**: `PUSH_TOOL body DIR N FILE`, or
  `gh api -X PATCH repos/OWNER/REPO/pulls/N -F body=@file`; not `gh pr edit
  --body-file` (it reads a retired GraphQL field and fails).
- **Force-push** only with `--force-with-lease`, only to your own pull
  request branch before it merges, to fold a review fix into its commit.
  Never to `main`, never after a merge.
- **Stacked pull requests**: avoid them. The repositories merge by rebase,
  which rewrites commits, so a pull request stacked on a merged one shows
  conflicts. When stacking is needed:
  - say so in the body;
  - after each merge, rebase the next one (`git rebase --onto origin/main
    <old base tip>`), push with `--force-with-lease`, wait for CI;
  - then say it is mergeable.

## Releases

- **Releases batch by default.** A pull request merges without a release
  commit, its changelog lines under `## Unreleased`, and ships with the
  next release.
- **A pull request carries its own release only when its change needs
  its own production reading**: a version run, a memory or resource
  change. Its last commit renames `CHANGELOG.md`'s `## Unreleased` to the
  next `## X.Y.Z` (subject `Release X.Y.Z`); merging it is the release.
  A release is its own unit, done by the session that built the work,
  started fresh from its status file.
- **`main` stays close to production**: a release goes out once
  unreleased work has waited a day, and before any version run, so its
  before/after reading holds only its own change.
- **A batch is released by the next releasing session, or `ops`** (also
  for a release that needs production writes a worker is denied). Its
  deploy watch reads each change in the batch.

## Branches and worktrees

- **Each piece of work has its own worktree** (`../<repo>-<name>`), on a
  branch named after the work, created from `main`.
- **The main checkout stays on `main`**: deploy tooling and imports read
  it.
- **Another session's worktree or branch is never committed to, checked
  out, rebased, pushed or removed.** One exception: a *closed* session's
  branch may be rebased and pushed with `--force-with-lease` by `ops`, or
  by the session the driver names, after an ask.
- **A worktree is removed once its branch has shipped**, along with its
  local branch. The next session that starts does it as housekeeping, or
  `ops` does it, with one command that asks the owner once:
  `~/repos/handbook/tools/cleanup.sh <worktree> <branch>...`. It refuses a
  dirty worktree and a branch with commits not on `origin/main`, so it
  cannot remove work that has not merged. The role rules deny a bare `git
  worktree remove` and `git branch -d/-D`: `cleanup.sh` is the only path.

## Dependencies

- **Pin the current release.** Look it up on the registry first (`npm
  view <pkg> version time`, `pip index versions <pkg>`). Benchmarks and
  checks run on that version.
- **A version held back on purpose** gets a Dependabot ignore rule, with
  a comment saying why and when it lifts.

## Ignore patterns

- **Anchor a pattern meant for one place**: `/data/`, not `data/`. A bare
  name matches at every depth. With a regenerated `data/` and a
  hand-written `engine/data/`, it silently excludes the tracked one, which
  then sits uncommitted and unbacked-up.
- **When a directory name repeats**, check `git ls-files <dir>` and `git
  check-ignore -v` for each one.
