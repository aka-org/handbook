Role: <driver | ops | worker -- optional, read by the launcher; else by name>
Model: <opus | sonnet | haiku -- optional; else the role's>
Handoff: <N>k <-- optional, read by the context hook: the fresh-start line, its note 30k below; else 150k>


You're session `<name>` (`claude -n <name>`; status `<notes>/status/<name>.md`, worktree `../<repo>-<name>`): <one line on what it delivers> in <repos>.

Read first: the handbook's `sessions.md` and the area pages these units
touch (<writing / git / operations / measuring / planning / ui>); the
project's context page, its CLAUDE.md in full, the plan's "<phase>" and each
backlog item named below (a brief of several items: each item and its tools
are read inside its own unit, not all up front). Name files and sections,
never the backlog or a long doc whole (the backlog is ~36k tokens: grep the
item); a brief is under 8 KB, a status file under 6 KB. Work in a new worktree
off `main`; first check that `main` still works (the area's check, or a
quick look at a page). Keep your status file (the handbook's
`templates/status.md`) current after each step: the driver reads it and
collects "Waiting on the user".
**Record state, don't message** (sessions.md, "Recording state"): message
the driver only when you wait on the owner, stop, or finish ("Done when");
a unit's end goes in the status file; `tools/state.sh event` for a merge, a release, your stop (`stop`) or your "Done when" met (`done`, the last step), a
blocked command (the detail in a file: `event blocked-command --file F`; auto
mode's refusals log themselves) or a clash; `state.sh claim` at the start
of a unit, naming files, never a folder (a folder clashes with another session's
one-function edit); heavy jobs through `state.sh slot run heavy --`. Ask the owner in
your window. <Units that wait on another session: `state.sh wait <kind> <detail>`.>

**Budget:** about <N>% of the week, sized from the ledger's rows of the
same kind (a case file about 0.2% each; a heavy replay is preceded by one
cheap run that may answer the question), never from the unit's look. The driver stops the session (`sessions.sh
--stop`) at its budget or when "Done when" is met, whichever comes first;
the session itself stops at <N+Y>% of the week and reports what is left.

## Ships as
- PR(s): <one branch and one PR for every unit that ships in the same window, a commit per unit; a separate PR only for work that ships at a different time, and why>. The PR opens only when every unit that ships together is done and the owner has OK'd the whole of it running locally; until then the branch may be pushed for safety, with no PR (git.md, "One session, one branch").
- Releases: <batched (the default: ships with the next release) / its own
  Release X.Y.Z commit last (a version run, a memory or resource change) /
  no (docs, CI)>. A version run names the grep that shows which job reads
  the changed functions (none: a plain release), and its key bump is a step
  of the code unit, not only a line here.
- Shared with other sessions: <files or branches another session also
  touches, and who goes first>

## Needs from the user
What only the user can do, known before the work starts: access (a GitHub
App's repositories, an org setting, a cloud role), approvals (a build, an
apply), billing, a merge order. For anything the session creates (a
repository, a bucket, a service account): the settings it applies itself,
matched to an existing one, and the user told what was set. A step the role
rules reserve to the owner (an infrastructure apply, a build approval) is
written as the owner's: "after the release, the owner runs the apply". An
external sample the work needs (a real paste, a real export) is named by its
path, or asked of the owner here; never assumed to exist. A unit that reads
the local store lists the store's refresh here when it needs newer data.
- <step> -- <when in the work>

## Settled decisions this touches
Quoted, each with where it is recorded (the design reference, the plan, a
decision file). Raise any step that conflicts with one before
building it.
- "<decision text>" -- <where>

## Housekeeping
Small jobs the driver collected, done first, each after the owner's
approval prompt (sessions.md, "A session's work"); leave the section out
when empty.
- <`~/repos/handbook/tools/cleanup.sh ../<repo>-<x> <x>` -- shipped in #<n> (the only cleanup path: a bare `git worktree remove` / `git branch -D` is denied)>

## Units
Each unit is sized to end under the `Handoff:` line (150k when unset; the status files' per-unit figures of earlier units, a table that builds up); at the line the session hands off and restarts fresh on the same branch (sessions.md, "Starting, stopping, resuming").
Each unit starts with its "Still open?" step, run before anything else: the
item may be done on main or its figures measured on older code. A figure
the unit needs is measured there, never copied from the backlog or the plan,
and a before/after compares against a fresh run on main, not a stored
baseline. `tools/brief-lint.py` flags a copied figure, a "to confirm" line
and a unit without the step.
A figure handed from another session names its counter (what was
counted, over which picks), so the two counts are comparable. A case-file
unit names the one or two rule lines and the one model file to read, never
"read the item" or a case file in full. Before a rule is offered as a case
file, it is searched for in the project's list of offline checks: a test may
already run it.
Probes print slugs, one line per pair or case; whole objects or per-state
output only on a flag (every later call re-reads what a probe printed).
1. **<unit>** (backlog `## <section>`, "<item's own wording>"). Still open?
   <`git log origin/main -- <paths>`, the code on main, the item's source
   status file; what says it is done>. Then: what to do, what to measure
   first (on main), which part of the backlog item it closes and which
   stays open.

## Done when
- [ ] <the unit's own result, checked end to end: measured / page checked / output identical>
- [ ] pyflakes / `npm run check` / `values_check.py` on what changed
- [ ] docs and changelog updated; backlog: done items removed, partial closure named
- [ ] runbook written or updated, if an operation changed
- [ ] PR open with Summary / Changes / Checked / Deploy notes; status file current
- [ ] after the owner's merge: worktree and branch removed with `~/repos/handbook/tools/cleanup.sh ../<repo>-<name> <name>` (the only cleanup path)

## Stop and ask when
<what is the user's call here: money, production, a settled decision, a heavy local job>
