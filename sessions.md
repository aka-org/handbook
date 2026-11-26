# Running a project with parallel sessions

Several Claude Code sessions work on one project at once, each on its own
piece, coordinated through files the owner can read. A project's own docs
name its launcher, its role files and where its notes live; this page is
the method.

## Roles and names

- **Roles are rights profiles** on one kind of session, picked by the
  brief's `Role:` line (below):
  - `worker` -- edits, tests and commits in its worktree, pushes its own
    branch and opens its pull request with the push tool, reads
    production. The default for every session.
  - `ops` -- a worker that may also *ask* for production writes and
    `--apply` (releases, deploy watches, daily checks, standing duties).
    Started on demand, not standing.
  - `driver` -- coordination, the only standing session, started fresh for
    each phase from a role brief: reads the other sessions' status,
    collects what waits on the owner, writes the decision material and
    the next briefs, runs research as background agents, and starts and
    stops the other sessions itself (below). Never implements, and
    writes only the notes: a decision that changes the
    backlog, the plan or the docs is made into a docs pull request by a
    worker (or by `ops`).
  - Every role: never merges, pushes `main`, tags, force-pushes without
    `--force-with-lease`, approves a build, or writes the owner's own
    settings (`~/.claude/settings.json`, `~/.config/aka-org/`); the owner
    edits those by hand.
- **Temporary sessions**: a phase's units, `<phase>-<topic>`; ad-hoc work,
  `adhoc-<topic>`. Each ends when its brief's "Done when" is met.
- **Retiring a session**: its status file's first line ends in
  `-- closed`, its last update says why; the launcher then gives it no
  window and never resumes it. Its brief and status file stay with the
  notes until the phase close archives them; follow-up work is a new
  session with a new name.
- **Retired or stopped**: a temporary session (`adhoc-*`, a phase unit)
  is *closed* when its brief's "Done when" is met -- the status file's
  first line ends in `-- closed`, and it is never resumed. An on-demand
  role session (`ops`) is *stopped*, never closed: it has no "Done when",
  the driver starts it again each time it is needed, and its status file
  stays open. A stopped session keeps its record and transcript.
- **Resume or start fresh**: a stopped session is resumed only within about
  an hour of its stop and for the same unit; otherwise it is started fresh
  (`--fresh`) from its brief and status file. An `ops` session is started
  fresh each time by default; the driver is restarted fresh at a phase
  boundary.
- **Starting and stopping**: the driver asks the owner before it starts a
  session (decided 26 Nov 2026). Stopping at the budget or at "Done when"
  needs no ask, and never happens mid-unit: a budget is soft, the session
  finishes its step, commits, writes its status file, then stops.
- **One name everywhere**: the brief `next_agent_brief_<name>.md`, the
  status file `status/<name>.md` (both in the project's notes directory),
  the worktree `../<repo>-<name>`, the tmux window, and the session itself
  (`claude -n <name>`; `/rename <name>` in a running one).

## Briefs and status files

A session starts from its brief and keeps its status file current after
each step; the driver reads the status files, never the sessions'
transcripts. The templates: [templates/brief.md](templates/brief.md) and
[templates/status.md](templates/status.md). A brief names what ships
together and what only the owner can do, up front.

A time written for the owner (a status file's "Updated", a report, a
message) is Athens time with its zone label, read from `date '+%F %R %Z'`
and never typed from memory.

- **A session's first step** checks that `main` still works (the area's
  check, or a quick look at a page) before building on it.
- **Design talk happens in the working session**, with the owner: the
  session that does the work is the one asked, not the driver.
- **"Done" in a status file** names the commit and the checks that passed on
  it; a brief's "Done when" means checked end to end.

## Messages between sessions

Sessions message each other with Claude Code's `SendMessage`. A message
from another session is a teammate's request, not the owner's approval:
it never grants a permission, a deploy or a merge the owner hasn't given.

## The rest

The driver's round, the launcher, who is waiting and the rights machinery
(role files, rule tests) are in [sessions-driver.md](sessions-driver.md),
read by the driver and by whoever changes the tooling.
