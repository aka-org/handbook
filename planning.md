# Planning: the backlog, phases, skills, memories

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

## Plans

When a plan is drafted in plan mode, its content is narrated in the reply
-- phases, key decisions, reasoning -- before asking for approval; the
approval prompt is not a substitute for reading it.

## Output

When asked to write or show data "somewhere" for review (a rendered table,
a comparison), default to a local file, not a published page; publish one
only when asked.

Review material for the owner to read and decide on (options, a measurement
review, a prompt) is Markdown in the project's notes, plus a rendered HTML
copy placed where the owner reads it and opened, because raw Markdown in
the notes directory is hard to read and the notes are never committed. The
folder, the renderer and how to open it on this machine are in
`workstation.md` ("Review files"). Re-render after every edit; send
screenshots only when asked or when a visual choice needs them.
