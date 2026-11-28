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
  watches for the merge itself ("The merge watch", below). The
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
  pushes its own branch (with `--force-with-lease` too, no prompt: a
  conflict rebase, a review fix folded in), opens its pull request with the
  push tool, reads production. The rule can't tell whose branch a push
  goes to; another session's branch is never pushed (git.md).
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

## The merge watch

After opening its pull request, a session runs
`~/repos/handbook/tools/pr-watch.sh <n>` (from its worktree, or with `-R
<owner>/<repo>`) as a background Bash command. It checks the pull request
every 60 s and costs no turn until something changes; then it prints one line
and exits, and the session acts on the line's kind:

- **`merged`**: bring the repository's main checkout up to date (`git -C
  <main checkout> pull --ff-only`, only when it is clean and on `main`: the
  handbook's is what every session imports and every hook runs, a project's
  is what its tools read), clean up (worktree, then branch, one command
  each), record a `pr-merged` event, and stop as the brief says.
- **`conflict`**: rebase on `origin/main`, run the checks, push with
  `--force-with-lease`, record a `clash` event naming the commit that
  collided, and start the watch again.
- **`red`, a required check**: read the log (`gh run view <run> --log-failed`),
  fix, commit, push, start the watch again.
- **`red`, a check that is not required, or anything that needs a setting,
  a secret or the owner's approval**: a "Waiting on the user" entry in the
  status file and a question in the window; start the watch again (a red
  check already there at the start is not reported twice).
- **`green`**: note "CI green, waiting on the merge" in the status file and
  start the watch again.
- **`closed`**: ask the owner whether the work is dropped or moves on.
- **`timeout`** (8 hours by default, `-t`): record a `note` event, write
  "waiting on the merge" in the status file and stop; the cleanup goes to a
  later brief's Housekeeping. The cap keeps a forgotten pull request from
  holding a session, its worktree and its claims open.

A background command, not a Monitor: a Monitor ends after at most 30 minutes
and each restart is a turn that re-reads the whole context.

**`/steward`**, Claude Code's own watch (CI failures, conflicts and review
comments, up to seven days, a turn for each), starts only from a line the
owner types: a session cannot start it. The owner types it in a session's
window instead of the session's own watch when a pull request will take
review comments over days; the session then runs no `pr-watch.sh` of its own.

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
