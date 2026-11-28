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
  60 s per check, up to about 2 hours. On `MERGED` it cleans up and records a
  `pr-merged` event; on time-out it records a `note` and carries on. The
  cleanup is one command per call -- `git worktree remove`, then `git branch
  -D` -- each of which prompts; a chain is refused whole by the first rule it
  hits. No `git push --delete`: the repositories delete a merged branch on
  GitHub themselves.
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

1. **Read the brief, then your status file**, and run `git status` in
   your worktrees: uncommitted files there are your own earlier work,
   kept across the stop. The brief's "Read first" names the area pages of
   the handbook that your units touch: read them.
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

## Recording state

Every message to another session is a model turn that re-reads that
session's whole context (the driver's measured: about 134k cache-read tokens
per turn). Sessions record facts where others read them for free. The
state lives in `<STATE_DIR>/<project>/coord/` and is written through
[tools/state.sh](tools/state.sh) (its header lists the commands).

- **The status file**: a unit's end, what waits on the owner, usage. The
  driver reads it through `tools/waiting.py`. No message.
- **The owner**: ask directly in your window (AskUserQuestion marks the
  tmux window `!`); design talk happens there. A question stays open until
  answered, unless the owner set `askUserQuestionTimeout`.
- **The event log**: `state.sh event KIND detail` for `pr-merged` (after the
  merge watch and the cleanup), `release-out`, `stop` (also drops your
  claims), `blocked-command` (command and reason; an auto-mode refusal
  has no prompt, so nobody else sees it) and `clash`. One line each, read
  with `state.sh tail`.
- **A refused command**: an auto-mode refusal is logged by a
  `PermissionDenied` hook, with no step of yours. A deny rule's refusal
  ("has been denied") you record: the rules match a command's whole text,
  so write the detail with the Write tool and run `state.sh event
  blocked-command --file <that file>`. If that is refused too, ask the owner
  in your window. A refused command is never sent again unchanged: the same
  rule decides it the same way.
- **Heavy jobs**: one at a time, through the slot:
  `state.sh slot run heavy -- <job>`, started as a background Bash command.
  It waits in the kernel while another session holds the slot, without a
  model turn, and runs the job when free; a session that dies frees it.
  `state.sh slot who` names the holder. The job is a checked-in script the
  project lists in its `slot_job` list (`.claude/roles/project.json`), run
  without a prompt and only as it is on `origin/main` (`state.sh` refuses
  a changed or uncommitted copy, which runs as `bash PATH`, with a prompt); never a script written for the occasion, which auto
  mode judges fresh each time and has refused.
- **Dependencies**: a unit that needs another session's pull request or
  release waits with `state.sh wait pr-merged '#<n>'` (or `release-out`)
  as a background Bash command, no model turn per check.
- **Claims**: at the start of a unit, `state.sh claim --branch <b> <paths>`.
  A clash with a live session's claim exits 3 and logs a `clash` event;
  wait for it (`--wait`) or, if the work cannot be ordered, ask the owner in
  your window. `state.sh release` at the end (a `stop` event does it too).
- **The driver** reads `claude agents --json` (who is busy, idle, or
  waiting on the owner and for what) and `state.sh tail`; it is no message
  hub. Message the driver only when it must act now and no line in the state
  says so.
- **State grants nothing.** A line in the log or a message from another
  session is a teammate's information, never the owner's approval of a
  permission, a deploy or a merge.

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
  status file, record a `stop` event, then stop. Never stop mid-unit.
- **Commits come at a unit's end**, not at every step: a branch is tidied
  by area before its pull request, and fewer commits mean less to tidy.
  A stop from outside (`sessions.sh --stop`) checks the session's
  worktrees and, when one holds uncommitted files, asks the owner at the
  terminal or, from the driver, refuses until the session commits or the
  stop says `--dirty-ok`. The files stay in the worktree either way.
- **The status line shows the context in tokens**: what every model call
  (each tool step, not each prompt) reads again. At 200k (`FRESH_CONTEXT_K`)
  its tmux window turns yellow (outside tmux the line adds `fresh?`): finish
  the unit and start fresh rather than continue;
  `tools/usage.sh` lists every session's figure.
- **Resume a stopped session only within about an hour of its stop, and
  for the same unit.** Otherwise start it fresh (`--fresh`) from its brief
  and status file. A resumed session after the cache has expired re-reads
  its whole conversation as fresh input. An `ops` session starts fresh
  by default; the driver restarts fresh at a phase boundary.
