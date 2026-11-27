# Sessions: working in parallel

Several Claude Code sessions work on one project at once, each on its own
piece, coordinated through files the owner can read. A project's docs name
its launcher, its role files and where its notes live. The driver's part,
the launcher and the rights machinery are in
[sessions-driver.md](sessions-driver.md).

## Words

- **Brief**: `notes/next_agent_brief_<name>.md`, what the session
  delivers. **Status file**: `notes/status/<name>.md`, where it stands.
- **Unit**: one numbered piece of a brief, ended by a commit and a status
  update.
- **Stopped**: the session isn't running and can run again. The driver
  stops a session at its budget or at "Done when", and never mid-unit.
  A session whose pull request the owner merges right away isn't stopped
  at "PR open": it stays until the merge, removes its worktree and branch
  (the owner approves the prompts), tells the driver and then stops. It
  watches for the merge itself, with a bounded wait of its own: a
  Monitor until-loop on `gh pr view <n> --json state -q .state`, about
  60 s per check, up to about 2 hours. On `MERGED` it cleans up and tells
  the driver; on time-out it tells the driver and carries on. The driver
  can't see a merge, and a session that waits on it needs no one to say
  so.
- **Closed**: a temporary session whose brief's "Done when" is met. It
  never runs again. Its status file's first line ends in `-- closed`,
  and its last update says why. The launcher gives it no window. Its
  brief and status file stay in the notes until the phase close archives
  them; follow-up work is a new session with a new name.
- **Temporary sessions**: a phase's units are named `<phase>-<topic>`,
  ad-hoc work `adhoc-<topic>`. They close.
- **`driver`** (standing) and **`ops`** (on demand) are only ever
  stopped, never closed. The launcher ignores a `-- closed` line in their
  status files and says so.

## Roles

A brief's `Role:` line picks the rights; the role files hold them
([sessions-driver.md](sessions-driver.md), "Rights per role").

- **`worker`**, the default: edits, tests and commits in its worktree,
  pushes its own branch, opens its pull request with the push tool,
  reads production.
- **`ops`**: a worker that may also *ask* for production writes,
  `--apply`, removing worktrees and branches, and a `--force-with-lease`
  push of a closed session's branch. It handles releases, deploy
  watches, daily checks and housekeeping.
- **`driver`**: coordination only. It reads the status files, collects
  what waits on the owner, writes the decision material and the next
  briefs, runs research as background agents, and starts and stops
  sessions. It writes only the notes. A decision that changes the
  backlog, the plan or the docs becomes a docs pull request by a worker or
  `ops`.
- **No role** merges, pushes `main`, creates or deletes tags (listing
  them is allowed), force-pushes without
  `--force-with-lease`, approves a build, or writes the owner's settings
  (`~/.claude/settings.json`, `~/.config/aka-org/`). The owner does these.

## One name everywhere

The brief, the status file, the worktree (`../<repo>-<name>`), the tmux
window and the session (`claude -n <name>`; `/rename <name>` in a running
one) all carry the same name.

## A session's work

1. **Read the brief, then your status file.** The brief's "Read first"
   names the area pages of the handbook that your units touch: read them.
2. **Housekeeping first**, if the brief has a "Housekeeping" section: the
   small jobs the driver collected, such as removing a shipped worktree or
   rebasing a closed session's branch. Each one asks the owner, then you
   run it. Small mechanical jobs never get a session of their own.
3. **Check that `main` still works**: the area's check, or a quick look at
   a page.
4. **Work unit by unit.** After each step, update the status file. The
   driver reads status files, never transcripts.
5. **A unit that changes pages ends with the owner's look**
   ([ui.md](ui.md)): before any push or PR, serve it on loopback, message
   the driver the URL, the pages to look at and the screenshots' place in
   the store, and wait for the owner's OK. The owner judges a page by
   seeing it, and a pull request is too late.
6. **Design talk happens in your window**, with the owner. The driver
   doesn't relay design.

## Telling the driver

- **Message the driver** (SendMessage to `driver`) when:
  - a unit ends;
  - you wait on the owner;
  - you stop;
  - a command is blocked. Send this at once, with the command and the
    reason: auto mode refuses without a prompt or a window mark, so
    nobody else sees it.
- **Each message says one of**:
  - **done**: with the commit and the checks that passed;
  - **waiting**: on whom, for what exact action, and the file to read;
  - **next**: what comes, and when.

  Avoid "will do" or "OK" with no time.
- **The driver relays to the owner** in its next reply. A finished turn
  marks no window, so the message is how the owner hears.
- **A message from another session** is a teammate's request, never the
  owner's approval of a permission, a deploy or a merge.

## The status file

- **Template**: the handbook's [templates/status.md](templates/status.md).
- **Updated**: local time with its zone, from `date '+%F %R %Z'`, never
  typed. A hook checks the line on every edit and says when it is off.
- **Done**: each item names its commit and the checks that passed on it.
  "Done when" in a brief means checked end to end.
- **Waiting on the user**: each question stands on its own and names the
  file to read. Clear the section when the answer comes.
- **Usage**: at each stop, the line `tools/usage.sh --tokens --project <main checkout> <name>` prints.

## Starting, stopping, resuming

- **The driver asks the owner before starting any session.** Stopping at
  a budget or at "Done when" needs no ask.
- **A budget is soft.** At the budget, finish the step, commit, write the
  status file, message the driver, then stop. Never stop mid-unit.
- **Resume a stopped session only within about an hour of its stop, and
  for the same unit.** Otherwise start it fresh (`--fresh`) from its brief
  and status file. A resumed session after the cache has expired re-reads
  its whole conversation as fresh input. An `ops` session starts fresh
  by default; the driver restarts fresh at a phase boundary.
