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
  watches for the merge itself ("The merge watch", below). The cleanup is
  one command, `~/repos/handbook/tools/cleanup.sh <worktree> <branch>...`
  (one prompt naming everything; it refuses a dirty worktree or a branch
  with commits not on `origin/main`). No `git push --delete`: the
  repositories delete a merged branch on GitHub themselves.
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

A brief's `Role:` line picks the rights (the full list: [sessions-driver.md](sessions-driver.md), "Roles").
A **worker** (the default) edits, tests and commits in its worktree, pushes
its own branch (`--force-with-lease` too, no prompt; another session's branch
never), opens its pull request with the push tool and reads production. `ops`
may also *ask* for production writes, `--apply`, removals and releases of
several sessions' work. The **driver** only coordinates and writes the notes.
**No role** merges, pushes `main`, creates or deletes tags (listing them is
allowed), force-pushes without `--force-with-lease`, approves a build, or
writes the owner's settings (`~/.claude/settings.json`,
`~/.config/aka-org/`): the owner does.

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
   seeing it, and a pull request is too late. The pull request itself opens
   only when every unit that ships together is done and the owner has OK'd
   the whole of it running locally (git.md, "One session, one branch").
6. **Fewer requests for the same work.** Every request re-reads the whole
   context, so: reads that don't depend on each other (several files,
   greps, pull request reads) go in one request, as parallel tool calls or one
   compound command; and a wait on a job, a build or CI is one background
   wait that ends when the thing does (`tools/wait.sh`, "Waiting" below),
   never repeated checks. Measured 30 Nov -
   2 Dec (2,216 requests): 965 were a single read-only call and 218 runs of
   two or more such calls followed each other, at most 21% of the requests
   if all merged (the real saving is lower, since some reads depend on the
   one before); 104 (5%) were polls. R1's wait on a 141-minute job took 48
   requests of repeated checks.
7. **Design talk happens in your window**, with the owner. The driver
   doesn't relay design.

## Waiting

One way to wait on a pull request, a job or a build:
`~/repos/handbook/tools/wait.sh pr [-R <owner>/<repo>] <n> [--until merged] |
job <name> | job --cron <cronjob> | build <id>`, as a background Bash
command. It reads every 60 s, costs no turn until it exits, and exits only on what needs action: a job
Complete or Failed, a build's end (an approval pending is waited through),
a pull request's merge, close, conflict, red check or green. It writes the
status file's `Waits on:` line itself when it starts, and sets it to
`nothing (last wait: <its line>)` when it ends, so the session does not
write either. `--until merged` is for a pull request already waiting on the
owner's merge: green is written to the status file only, and the wait wakes
the session on red, merge or close. `job --cron` is for a scheduled job that
has not started: it waits for the first Job the CronJob creates after the
call, then for that Job's end.

One way to read a pull request's status now, without waiting:
`~/repos/handbook/tools/pr-watch.sh --once <n> [-R <owner>/<repo>]`, one
line (state, mergeable, the checks: red and pending named) and the watch's
exit code (7: a check still pending). Not a `gh pr view` or `gh pr checks`
composed for the occasion: one command is one prompt pattern the owner
learns, and the line is the same in every session. The details a pull
request's body or a failed check's log need are read with `gh` as before.

- **A background shell for a single "done"**, a Monitor only for a stream
  of separate lines that each need a look (a log being tailed). Two waits
  on one event are two wakes at full context.
- **A wait on a log line starts at the trigger's own time** (`--since`
  the rollout's or the restart's timestamp), not a relative window such as
  `--since=5m`: that matched the startup's own earlier line and let timings
  run before the pod was ready.
- **The stop guard** (`tools/pr-guard.py`) refuses an end of turn, once,
  while the `Waits on:` line names a job, a build, CI or `#<n>` that no
  running wait covers, or while the turn's last message promises to act on
  something's end ("I'll record whether it completes") and no wait runs.
- **Waiting on your own background command** (a local replay, a script), the
  line reads `Waits on: my background command: <what it computes>, output in
  <file>`. The guard takes the words job, build, CI, checks, deploy, rollout
  and `#<n>` for something `wait.sh` waits on, so leave them out of the line,
  and out of the last message's "I'll ... when it finishes": the command
  wakes the session by itself.

## The merge watch

After opening its pull request, a session runs
`~/repos/handbook/tools/wait.sh pr <n>` (from its worktree, or with `-R
<owner>/<repo>`) as a background Bash command; it runs `tools/pr-watch.sh`,
whose lines it passes on. It prints one line and exits when something
changes, and the session acts on the line's kind:

- **`merged`**: bring the repository's main checkout up to date (`git -C
  <main checkout> pull --ff-only`, only when it is clean and on `main`: the
  handbook's is what every session imports and every hook runs, a project's
  is what its tools read), clean up (`tools/cleanup.sh`) and stop as the
  brief says. The watch has already recorded the `pr-merged` event.
- **`conflict`**: rebase on `origin/main`, run the checks, push with
  `--force-with-lease`, record a `clash` event naming the commit that
  collided, and start the watch again.
- **`red`, a required check**: read the log (`gh run view <run> --log-failed`),
  fix, commit, push, start the watch again.
- **`red`, a check that is not required, or anything that needs a setting,
  a secret or the owner's approval**: a "Waiting on the user" entry in the
  status file and a question in the window; start the watch again (a red
  check already there at the start is not reported twice: the watch names
  it once on its "watching" line, then waits for a change, so a pull request
  blocked on a required check stays watched).
- **`green`**: ask the owner for the merge and start `wait.sh pr <n>
  --until merged`; it writes the wait on the merge to the status file and
  wakes the session only on red, merge or close.
- **`closed`**: ask the owner whether the work is dropped or moves on.
- **`timeout`** (8 hours by default, `-t`): record a `note` event, write
  "waiting on the merge" in the status file and stop; the cleanup goes to a
  later brief's Housekeeping. The cap keeps a forgotten pull request from
  holding a session, its worktree and its claims open.

A background command, not a Monitor: a Monitor ends after at most 30 minutes
and each restart is a turn that re-reads the whole context. "Background"
means the Bash tool's `run_in_background`, which tracks the command and wakes
the session when it exits; never a trailing `&` (untracked: the merge's line
wakes no one). A hook in every role (`tools/bg-check.py`) refuses `wait.sh`,
`pr-watch.sh` and `state.sh watch` / `wait` ending in `&`; the same holds for
every wait command in this page.

The watch is started by hooks, not memory. `tools/pr-guard.py`, in every
role, does three things:

- **After a pull request opens** (a Bash command that ran `ghpr open` or `gh
  pr create` and printed its URL), it adds the exact `wait.sh pr -R ...`
  command to start.
- **At a stop**, it refuses once while one of the session's open pull
  requests has no `pr-watch.sh` (which `wait.sh pr` runs) running under the session's `claude`
  process. It names the pull request and the command.
- **At a start** (a fresh start or a resume), it lists the session's open
  pull requests that have no watch, with the command for each. A restart
  ends every background command, so this is how the watches come back.

"The session's open pull requests" are the open pull requests of its
worktrees' branches. The worktrees are the ones its status file's opening
lines name, plus every `<repo>-<name>` beside the main checkouts.
`ghpr` cannot start the watch itself: a watch wakes only the session that
started it.

**`/steward`**, Claude Code's own watch (CI failures, conflicts and review
comments, up to seven days, a turn for each), starts only from a line the
owner types: a session cannot start it. The owner types it in a session's
window instead of the session's own watch when a pull request will take
review comments over days. The session then runs no `wait.sh pr` of its
own, and names the pull request on its `Waits on:` line (`/steward watches
#<n>`), so the stop guard lets it go (the guard accepts the line only when
it says `/steward`, a restart or a hand-off).

## Who owns a pull request

- **The session that opens a pull request owns it until it merges.** It
  starts the watch at once and keeps it running while it starts its next
  unit. The watch costs no turn, and its line wakes the session between
  steps.
- **At a restart** (a handoff, a budget stop), the status file's `Waits
  on:` line names each open pull request and its watch command:
  `Waits on: the merge of handbook #31 (~/repos/handbook/tools/wait.sh pr
  -R aka-org/handbook 31)`. Naming it there lets the stop guard pass, but
  only a line that says "restart", "handoff" or "handed to" (or `/steward`):
  a session that still runs keeps its own watch, and the guard refuses a
  `Waits on:` line that only waits on the owner. The start hook reminds the
  next run to start the watch again.
- **A session closing for good hands its open pull requests to `ops`,**
  by name. Its `Waits on:` line says `#<n> handed to ops`, and the driver's
  next brief for `ops` carries the watch command. Until then, the watch's
  `pr-merged` and `ci-red` events reach the driver through `state.sh watch`.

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
- **The event log**: `state.sh event KIND detail` for `pr-merged` and
  `ci-red` (written by `pr-watch.sh` itself when the pull request merges or
  a check fails), `release-out`, `stop` (you stop with work left) and
  `done` (your brief's "Done when" is met, written as your last step);
  both drop your claims and wake the driver's watch, `handoff` and `near-handoff` (see "Starting, stopping, resuming"), `blocked-command` (command and reason; an auto-mode refusal
  has no prompt, so nobody else sees it) and `clash`. One line each, read
  with `state.sh tail`.
- **A refused command**: an auto-mode refusal is logged by a
  `PermissionDenied` hook, with no step of yours. A deny rule's refusal
  ("has been denied") you record: the rules match a command's whole text,
  so write the detail with the Write tool and run `state.sh event
  blocked-command --file <that file>`. If that is refused too, ask the owner
  in your window. A refused command is never sent again unchanged: the same
  rule decides it the same way. The same match refuses a status note, an
  event or a commit message that quotes the denied text (a flag, a
  protected path): write such text with the Edit tool into the status
  file, or into a file passed with `--file` (an event) or `-F` (a commit).
- **Heavy jobs**: one at a time, through the slot:
  `state.sh slot run heavy -- <job>`, started as a background Bash command.
  It waits in the kernel while another session holds the slot, without a
  model turn, and runs the job when free; a session that dies frees it.
  `state.sh slot who` names the holder. The job is a checked-in script the
  project lists in its `slot_job` list (`.claude/roles/project.json`), run
  without a prompt and only as it is on `origin/main`. A new or changed
  script in the session's own worktree (a measurement script's first run)
  still runs in the slot, with a prompt: `state.sh slot run heavy -- bash
  PATH` (or `-- python3 PATH`); `state.sh` refuses only the bare path,
  which the rules would let through unreviewed. Never a script written for
  the occasion outside the repository, which auto mode judges fresh each
  time and has refused.
- **Dependencies**: a unit that needs another session's pull request or
  release waits with `state.sh wait pr-merged '#<n>'` (or `release-out`)
  as a background Bash command, no model turn per check.
- **Claims**: at the start of a unit, `state.sh claim --branch <b> <paths>`.
  A clash with a live session's claim exits 3 and logs a `clash` event;
  wait for it (`--wait`) or, if the work cannot be ordered, ask the owner in
  your window. `state.sh release` at the end (a `stop` event does it too).
- **Messages to the driver**: only when you wait on the owner, stop, or
  finish (your brief's "Done when"), or when it must act now and no line
  in the state says so. A unit's end goes in the status file, never in a
  message: the driver reads it at its next round, and each message is a
  driver turn at its whole context and, relayed, an interruption of the
  owner.
- **State grants nothing.** A line in the log or a message from another
  session is a teammate's information, never the owner's approval of a
  permission, a deploy or a merge.

## The status file

- **Template**: the handbook's [templates/status.md](templates/status.md).
- **One call writes it**: `tools/state.sh status [-m NOTE] [--waits TEXT]
  [--add SECTION TEXT]... [--usage]` stamps `Updated:` with the time now
  (and the note), sets `Waits on:`, appends a one-line item to a section
  and adds the usage figures, so a stamp, a field and the usage lines
  are one call, not a `date`, a `usage.sh` and an edit. A multi-line Done
  item is still an edit (Read the lines first, then Edit). The driver
  stamps its own notes files the same way (`--file notes/owner_list.md`;
  `--add Decided TEXT` to a decisions file).
- **Updated**: local time with its zone, from `date '+%F %R %Z'`, never
  typed. A hook checks the line on every edit and says when it is off.
- **Done**: each item names its commit and the checks that passed on it.
  "Done when" in a brief means checked end to end.
- **Waiting on the user**: each question stands on its own and names the
  file to read. Clear the section when the answer comes.
- **Weekly practice figures**: `tools/practice-figures.py --project <main checkout> --since <Monday>` prints, per day and per session, the cost per request, the share of cost at 120k and 150k or more, full cache re-writes, tool calls per request, runs of read-only requests and polls (weights are an assumption, named in its docstring); then a "repeated requests" table (per kind of call: calls, sessions, runs of the same kind in a row, the requests a merge would save, their median context) and the count of Edit calls refused for want of a Read: the candidates for the next script, skill step or allow rule. The driver runs it for the Friday lessons review, before and after a change of practice.
- **Usage**: at each stop, `state.sh status --usage` adds both lines below
  to "## Usage". By hand: the line `tools/usage.sh --tokens --project <main checkout> <name>` prints, and the line `tools/usage.sh --tokens --flow --line --project <main checkout> <name>` prints (fresh-start cost, the context at each unit's end, handoff and stop, cold resumes, ticks, calls past the break-even line). The driver's weekly table is `usage.sh --tokens --flow --since <Monday>`; its closing lines state the rule it tests ([sessions-driver.md](sessions-driver.md), "When a unit's end should fall").
- **The cost ledger**: at its end, with its lessons, a session adds one
  row per unit of its brief to the project's `notes/cost_ledger.md`: date,
  session, unit, backlog item(s), what was done in a line, kind, weighted
  tokens, week %. A standing session (`ops`) also names the pull request in
  the row, since its unit numbers repeat from brief to brief.
  `tools/usage.sh --tokens --units --project <main checkout> <name>` prints the session's parts (a part ends at each commit
  and each status note, summed across fresh restarts and sub-agents) with
  their weighted tokens and week %; a unit's row adds up its parts. The
  week % is a fit (`usage.sh --tokens --fit`, about +-6%), not a reading.
  The file's header names the kinds and the weights; it is never archived.

## Starting, stopping, resuming

The driver's side (who starts and stops, the launcher's forms) is in
[sessions-driver.md](sessions-driver.md); what a session does:

- **A budget is soft.** At the budget, finish the step, commit, write the
  status file, record a `stop` event, then stop. Never stop mid-unit.
- **Commit at every step that passes its checks**, a work-in-progress
  commit on the branch; the branch is tidied by area before its pull
  request. Every stop, whatever its cause (budget, the owner's word, a
  wait), commits first, so nothing sits uncommitted in a worktree. A stop
  from outside checks the worktrees for uncommitted files first.
- **Every model call re-reads the whole context** (a call is each tool
  step), so a unit ends and the next starts fresh once the context is large:
  the session's handoff line is its brief's `Handoff: <N>k` (the driver sets
  it per session; 150k when the brief has none, and the figures below are
  for that default). A hook (`tools/context-note.py`) adds a note 30k below
  it, at 120k by default ("plan to finish this unit"), and records
  a `near-handoff` event (once per session; the driver's watch reports it, so
  the owner is asked to plan the refresh), and at the line adds
  ("finish the current step, commit, write Next in the status file, trim the
  status file under 6 KB with history to the proposals or the archive, record
  `state.sh event handoff <what is done, what is next>`, end your turn";
  `state.sh event handoff` warns when the file is still over 6 KB).
  **The rule, concrete:** at a unit boundary, restart fresh when the
  context is 120k or more and a whole unit follows; for a short tail (a
  merge, a deploy watch, a fix of a few steps) go on. State two answers
  before choosing: does the next unit fit in the room left before 150k,
  and is the current context of any use to it (a local cluster, replay
  tools, URLs it needs)? Restart only when it does not fit and the context
  is useless to it; a fresh start re-reads about 100k anyway. A threshold
  alone is not the decision. 150k is the hard
  stop. It rests on one project's transcripts, 23 Nov - 2 Dec
  (relative cost, Opus prices): a request costs 11k at 50-75k of
  context, 16k at 100-125k, 21k at 150-175k and 32k from 200k; a fresh start
  ends its first 40 requests at 60-85k; so a restart pays back after about
  50 requests at 120k and 30 at 150k, and a unit runs 80-150 requests. The
  days before the 150k rule spent 46-96% of their cost at 150k or more;
  after it, 0-11%. A restart does not count the work lost at a handoff or
  the answer quality at large contexts.
  Never forced, never mid-step. The driver's watch restarts the session
  fresh (`--stop`, then `--detach --fresh`); with no driver the window is
  marked and the owner runs `cs --fresh NAME`. A session never restarts
  itself. The status line shows the context; its tmux window turns yellow
  at 200k (`FRESH_CONTEXT_K`), the owner's signal.
- **A release is its own unit**, done by the session that built it, started
  fresh from its status file; `ops` only for a release that batches several
  sessions' pull requests or needs production writes a worker is denied.
- **A session is ready to be restarted or stopped only when all of these
  hold**; the driver checks them before `--stop` or `--fresh`, and
  `state.sh event handoff` checks what it can and refuses with the missing
  item:
  1. Work committed (no uncommitted files in its worktree), and pushed if a
     pull request is open.
  2. The status file written (`Updated` at or after the handoff), under 6 KB,
     history archived.
  3. Lessons for this stretch appended to `notes/lessons/<name>.md`, once,
     at the session's end (a session that runs on for a week appends them
     weekly; the backlog lines it found are written once too, in its pull
     request's backlog commit, and while it runs it keeps both to itself):
     at most five, only what cost something, each as what happened (with the time,
     commit or file), its cost, its cause (rule missing, rule there but
     missed, tool gap, brief or plan wrong, source changed under us, went
     well) and the fix with the file it goes in. Never in the status file,
     which is trimmed.
  4. No background shell or task running: stop every watcher, poll, dev
     server or job tail you started, and name any still needed in the
     status file with how to restart it (a dev server; a `wait.sh`
     goes on the `Waits on:` line, "Who owns a pull request"). A session with a
     background task makes Claude Code ask "exit anyway?", and the
     launcher's `--stop` then refuses. A server the owner reviews runs in
     its own tmux window (the project's devenv), never as a session's
     child; restart it with the devenv's own restart command (a project's
     `start.sh restart api`: it stops only the pid its pid file names),
     never `kill` plus keystrokes into the owner's window.
  5. No measurement or job mid-run: wait for it, or record its name and how
     to read its result for the next start.
- **Resume a stopped session only within about an hour of its stop, and
  for the same unit.** Otherwise start it fresh. A resumed session after
  the cache has expired re-reads its whole conversation as fresh input.
