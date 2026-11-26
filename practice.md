# Engineering practice

## The backlog

Each project keeps one backlog file of outstanding work, by component.

- **Done items are removed** entirely, not left marked "resolved" with a
  write-up: the backlog shows only outstanding work, not a changelog. A
  completed item's rationale worth keeping goes in the code's comments or a
  design doc.
- **Check it at both ends**: before starting work, check whether it
  overlaps an existing item and cross-reference it explicitly, quoting the
  item's own wording; after each shipped, independently verified unit of
  work, check again for anything now fully closeable -- not batched to the
  end of a multi-phase effort.
- **Partial closure is named**: when work addresses only part of an item,
  say which parts are done and which remain; the item's remaining scope
  must read on its own.
- **Partial work is tracked when it ships**: when a first version ships
  with pieces deferred, each deferred piece becomes a backlog bullet under
  its component in the same pass, not a remark in a commit or a comment.
  Before opening a new area, check whether a partial one should be
  finished first.

## Thresholds and cutoffs

When working in an area, check every cutoff, threshold or fixed weight it
uses and say which kind it is: **fitted** on real data (a measured gap, a
percentile checked against named cases), a **stated definition** (chosen on
purpose, its effect measured), or **arbitrary** (a hand-picked number with
nothing behind it). Fix or measure an arbitrary one when it's in scope;
otherwise record it in the backlog under its component.

## Static analysis after a change

Run a static checker (pyflakes for Python, the type checker for the
frontend) over every file a change touched before calling it done, not just
a syntax check: it catches an import left behind after the code using it
moved, a name that no longer exists after a rename.

## Testing from a clean environment

A development machine's data directory can carry leftovers from earlier
runs, which hide a bug where one step assumes another's output already
exists. Verify a pipeline or job change against a genuinely fresh
environment -- an emptied data directory or, better, the real container
image against a disposable storage prefix -- not only a rerun on a machine
with prior output cached.

## Fixes reach every similar case

When a bug or miscalibration is fixed in one signal, check or function,
scan the structurally similar ones nearby for the same pattern (the same
unweighted presence test, the same missing floor, the same unhandled edge)
before calling the fix finished.

## Runtime upgrades

The runtimes the images run (Python, Node) and their base images are
upgraded on purpose, never by a dependency batch: evaluated once a year,
and at the latest 12 months before the running version's end of life. An
upgrade is its own piece of work on a branch, with the images built and the
outputs shown identical under the old and new runtime, as for an engine
change. A library whose new version needs a newer runtime waits for it
(Dependabot's config holds it back, with a comment saying why). Each
project keeps its runtimes' dates and its upgrade runbook.

## Verification tooling stays

A script written to check or debug something that could be needed again is
generalised slightly (arguments, not hard-coded paths) and kept in the
repository's matching tool directory with a README entry, not left in a
scratchpad. Look there before writing a new one.

## Ignore patterns

A bare directory name in `.gitignore` (`data/`, no leading slash) matches
that name at every depth. In a repository with two directories of one name
that differ in purpose (a regenerated `data/` and a hand-written
`engine/data/`), the pattern silently excludes the tracked one, which then
sits uncommitted and unbacked-up. Anchor a pattern meant for one place
(`/data/`), and when a name repeats check `git ls-files <dir>` and
`git check-ignore -v` for each directory of that name.

## Memories

A memory is for a preference of the owner's or a fact about them and the
machine, never for how a project works (that is a doc of the project) nor
how any project is worked (that is the handbook). When a rule is learned
that belongs in one of those, it is written there and not kept as a memory;
a phase's close reads the project's memory index for ones to move.

## Judging whether a feature is needed

Don't judge whether an existing feature, command or code path is still
needed from whether it happened to be used during a session: a session's
work is scoped to what was asked. Check whether that area was ever in scope
for the work done, and ask directly.

## Procedures become skills

A procedure a session runs more than twice becomes a skill (the project's
`.claude/skills/`), its runbook or doc staying the source: the skill is
the short trigger and the steps' order, not a second copy of the reasons.
Candidates are noticed while working and listed, not built on the spot.

## Phases

Work runs in phases of a plan, each handed to a fresh session with a
brief.

- **Closing a phase**: every file the phase left in the scratch notes
  directory is checked against the durable docs (the design reference, the
  user-facing docs, the plan); whatever isn't recorded is written there (or
  into the backlog if still open); the note is archived outside the
  repository, and anything citing it points at the doc instead. Only the
  next phase's brief stays. The close also asks which procedure of the
  phase ran more than twice and has no skill yet, and lists each as a
  candidate (the backlog, or the next brief).
- **The next brief**: at a phase's end, the next phase's brief is written
  out in the final reply, ready to paste, and saved in the notes
  directory, updated to the current state: what landed, the budget, the
  operational lessons, the open questions the next phase must ask.
